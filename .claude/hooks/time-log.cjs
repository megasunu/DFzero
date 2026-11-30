#!/usr/bin/env node
// time-log: records how long Claude's work takes, to find what to make faster. A temporary system.
//
// One log per session (.claude/time-log/<session>.jsonl, not committed), three sources:
//   hook   PreToolUse / PostToolUse / PostToolUseFailure time each tool call, in a detailed category
//          (git by subcommand, gate, game tests, smoke, editing, GitHub ...) and whether it failed.
//          UserPromptSubmit / Stop bound each turn - from the user's message to the end of the answer -
//          and Stop adds the turn's output tokens and context size, read from the transcript.
//   mark   `node .claude/hooks/time-log.cjs mark 작업 <유형> <이름>` starts a task;
//          `mark <단계>` starts a phase. tools/check.py adds one GateStep line per gate step.
//          `mark 작업` also prints when the last CI should turn green (ETA_SEC + CI_SEC); `mark CI 초록|빨강 [시각]`
//          records when it really did.
//   report `node .claude/hooks/time-log.cjs report [file]` - markdown tables of a log (the latest by default).
//   summary `node .claude/hooks/time-log.cjs summary [task]` - the fixed one-row table for a merge request and #237.
// A gap of over PAUSE_SEC with no tool in a turn is 멈춤 and left out of working time. A missing log with a
// non-empty transcript (a new container) is rebuilt from the transcript first (`restore`).
//
// The hook never blocks a tool call or a prompt: on any error it prints nothing and exits 0.

"use strict";

const fs = require("fs");
const path = require("path");

function logDir(env) {
  return path.join(env.CLAUDE_PROJECT_DIR || process.cwd(), ".claude", "time-log");
}

function logFile(dir, sessionId) {
  const safe = String(sessionId || "unknown").replace(/[^A-Za-z0-9_-]/g, "_");
  return path.join(dir, `${safe}.jsonl`);
}

// The most recently written log, or null when there is none yet.
function latestLog(dir) {
  let names;
  try {
    names = fs.readdirSync(dir).filter((n) => n.endsWith(".jsonl"));
  } catch {
    return null;
  }
  const files = names.map((n) => path.join(dir, n));
  files.sort((a, b) => fs.statSync(b).mtimeMs - fs.statSync(a).mtimeMs);
  return files[0] || null;
}

const git = (sub) => new RegExp(`\\bgit\\s+(?:-[cC]\\s+\\S+\\s+)*(?:${sub})\\b`);
// A repository script run by python - reading or searching the file is not running it.
const pyRun = (script) => new RegExp(`\\bpython[\\d.]*\\s+(?:-\\S+\\s+)*\\S*\\b${script}\\.py\\b`);

// Shell categories, heaviest first: a mixed command is timed under the first that matches.
const BASH = [
  ["저장소 저장 - 올리기", git("push")],
  ["저장소 저장 - 커밋", git("commit")],
  ["깃 - 병합", git("merge")],
  ["화면 확인", pyRun("ui_smoke")],
  ["전체 게이트", pyRun("check")],
  ["골든 갱신", /UPDATE_GOLDEN=1/],
  ["게임 테스트", /(?<!install\b[^\n;&|]*)\bpytest\b/],
  ["서식 자동 수정", /ruff\s+format(?![^\n;&|]*--check)/],
  ["서식·문법 검사", /ruff\s+(check|format)/],
  ["훅 테스트", /node\s+--test/],
  ["환경 준비", /pip3?\s+install|git\s+config/],
  ["깃 - 작업 복사본", git("worktree")],
  ["깃 - 가져오기", git("fetch|pull")],
  ["깃 - 커밋 준비", git("add")],
  ["깃 - 브랜치 전환", git("checkout|switch|branch|reset|stash")],
  ["파일 편집 - 셸", /python3?\s+-\s*<<|\bcat\s*>|\bsed\s+-i|\b(cp|mv|rm|tee)\s/],
  ["라이브러리 코드 조사", /python3?(\.\d+)?\s+-c\b/],
  ["깃 - 조회", git("status|log|diff|show|rev-parse|ls-remote|merge-base|blame")],
  ["코드 검색", /\b(grep|rg|find)\s/],
  ["파일 읽기", /\b(cat|head|tail|wc)\s|\bsed\s+-n/],
  ["환경 확인", /\b(ls|which|pwd|df|du|date)\b|--version/],
  ["시간 기록", /time-log\.cjs\s+(mark|report)\b/], // last: `mark x && <real work>` is timed as the work
];

const GROUPS = {
  "시간 기록": "기타",
  "화면 확인": "검사·실행",
  "전체 게이트": "검사·실행",
  "골든 갱신": "검사·실행",
  "게임 테스트": "검사·실행",
  "서식 자동 수정": "편집",
  "서식·문법 검사": "검사·실행",
  "훅 테스트": "검사·실행",
  "환경 준비": "환경 준비",
  "라이브러리 코드 조사": "조사",
  "코드 검색": "조사",
  "파일 읽기": "조사",
  "이미지 확인": "조사",
  "환경 확인": "조사",
  "하위 에이전트": "기타",
  스킬: "기타",
  웹: "조사",
};

function group(cat) {
  if (GROUPS[cat]) return GROUPS[cat];
  const head = cat.split(" - ")[0];
  return ["깃", "저장소 저장", "파일 편집", "깃허브", "세션"].includes(head) ? (head === "파일 편집" ? "편집" : head) : "기타";
}

function githubCategory(name, input) {
  if (/rerun/.test(String((input && input.method) || "") + name)) return "깃허브 - 자동 검사 다시 돌리기";
  if (/review|pull_request_comment/.test(name)) return "깃허브 - 병합 요청 댓글·리뷰";
  if (/pull_request/.test(name)) return "깃허브 - 병합 요청";
  if (/issue/.test(name)) return "깃허브 - 이슈";
  if (/actions|check_run|job_logs|workflow/.test(name)) return "깃허브 - 자동 검사 조회";
  return "깃허브 - 기타";
}

// Every category a tool call touches, heaviest first (only shell commands can have more than one).
function categories(tool, input) {
  if (tool === "Bash") {
    const cmd = String((input && input.command) || "");
    const hits = BASH.filter(([, re]) => re.test(cmd)).map(([cat]) => cat);
    return hits.length ? hits : ["기타 명령"];
  }
  if (["Edit", "Write", "NotebookEdit"].includes(tool)) return ["파일 편집 - 도구"];
  if (tool === "Read") {
    return [/\.(png|jpe?g|gif|webp|bmp)$/i.test(String((input && input.file_path) || "")) ? "이미지 확인" : "파일 읽기"];
  }
  if (tool === "Grep" || tool === "Glob") return ["코드 검색"];
  if (tool.startsWith("mcp__github__")) return [githubCategory(tool.slice(13), input)];
  if (tool.startsWith("mcp__claude-code-remote__")) {
    const name = tool.slice(25);
    if (/pr_activity/.test(name)) return ["깃허브 - 알림 설정"];
    if (/send_later|trigger/.test(name)) return ["세션 - 예약"];
    return ["세션 - 기타"];
  }
  if (tool === "ReadNotifications") return ["세션 - 알림 읽기"];
  if (tool === "ToolSearch") return ["세션 - 도구 불러오기"];
  if (tool === "Agent") return ["하위 에이전트"];
  if (tool === "Skill") return ["스킬"];
  if (tool === "WebFetch" || tool === "WebSearch") return ["웹"];
  return ["기타 도구"];
}

function classify(tool, input) {
  return categories(tool, input)[0];
}

// Output tokens of a transcript slice (one turn) and the context size at its last request.
function turnTokens(text) {
  const seen = new Map();
  for (const line of text.split("\n")) {
    if (!line.trim().startsWith("{")) continue;
    let e;
    try {
      e = JSON.parse(line);
    } catch {
      continue;
    }
    const usage = e.message && e.message.usage;
    if (e.isSidechain || !usage) continue;
    seen.set(e.message.id || seen.size, usage); // one message can span several lines
  }
  let output = 0;
  let context = 0;
  for (const u of seen.values()) {
    output += u.output_tokens || 0;
    context = (u.input_tokens || 0) + (u.cache_creation_input_tokens || 0) + (u.cache_read_input_tokens || 0);
  }
  return { output, context };
}

// One log line for a hook event, or null for events this log does not keep.
function record(input, now) {
  const ev = input.hook_event_name;
  if (ev === "PreToolUse") {
    const tool = String(input.tool_name || "");
    const [cat, ...also] = categories(tool, input.tool_input);
    return { t: now, ev, tool, cat, ...(also.length ? { also } : {}), id: input.tool_use_id };
  }
  if (ev === "PostToolUse" || ev === "PostToolUseFailure") {
    const line = { t: now, ev: "PostToolUse", id: input.tool_use_id, ok: ev === "PostToolUse" };
    // how much the call put into the context - to see whether long thinking follows big outputs
    if (input.tool_response !== undefined) line.size = JSON.stringify(input.tool_response).length;
    return line;
  }
  if (ev === "UserPromptSubmit") return { t: now, ev, kind: promptKind(input.prompt) };
  if (ev === "Stop") return { t: now, ev };
  return null;
}

// What started a turn: a person's message, a background task's notification, the queued remote
// notifications (PR activity, other sessions - same wrapper, no task id), or a hook's feedback.
// Only the kind is kept - the log never holds message text (the repository is public).
function promptKind(prompt) {
  const p = String(prompt || "").trimStart();
  if (p.startsWith("<task-notification>")) {
    return /<task-type>queued-remote-notifications<\/task-type>/.test(p) ? "원격알림" : "알림";
  }
  if (/^\w+ hook feedback:/i.test(p)) return "훅피드백";
  return "사람";
}

const BG_STATUS = ["completed", "failed", "killed"];

// The task id and status of each notification in a prompt - nothing else of it.
function notifications(prompt) {
  return String(prompt || "")
    .split("<task-notification>")
    .slice(1)
    .flatMap((part) => {
      const id = (part.match(/<task-id>([A-Za-z0-9_-]{1,64})<\/task-id>/) || [])[1];
      const status = (part.match(/<status>(\w+)<\/status>/) || [])[1];
      return id ? [{ id, status: BG_STATUS.includes(status) ? status : "기타" }] : [];
    });
}

// Extra log lines for background tasks: a start when a call answers with a background task id, an end
// when its notification comes in or when TaskStop stops it (a stopped task sends no notification).
function backgroundLines(input, now) {
  const ev = input.hook_event_name;
  if (ev === "UserPromptSubmit") {
    if (promptKind(input.prompt) !== "알림") return [];
    return notifications(input.prompt).map((n) => ({ t: now, ev: "BgEnd", ...n }));
  }
  if (ev !== "PostToolUse") return [];
  const response = input.tool_response;
  const id = response && typeof response === "object" && response.backgroundTaskId;
  if (id) return [{ t: now, ev: "BgStart", id: String(id), call: input.tool_use_id }];
  const stop = input.tool_name === "TaskStop" && (input.tool_input || {});
  const stopped = stop && (stop.task_id || stop.shell_id);
  return stopped ? [{ t: now, ev: "BgEnd", id: String(stopped), status: "stopped" }] : [];
}

// A task's usual length from start to push, by kind: medians of the records. Change them from the report's expected-green table. 조사 opens no PR.
const ETA_SEC = { 버그: 240, 설정: 240, 규칙: 240, 자동검사수정: 240, 문서: 240, 리팩터링: 540, 기능: 720, 기타: 720 };
const PAUSE_SEC = 600; // a gap in a turn longer than this is 멈춤, not thinking (2026-11-30 user decision)
const CI_SEC = 190; // check + ui-smoke, the last 11 PR runs took 3:00-3:18

// Times are stored in UTC and shown in Korean time (UTC+9, no daylight saving): "2026-10-19 09:07:10".
const kst = (iso) => new Date(Date.parse(iso) + 9 * 3600 * 1000).toISOString().slice(0, 19).replace("T", " ");

function eta(kind, t) {
  if (kind === "조사") return null;
  const sec = (ETA_SEC[kind] || ETA_SEC.기타) + CI_SEC;
  return { sec, green: new Date(Date.parse(t) + sec * 1000).toISOString() };
}

// Task kinds as the skill lists them. A kind written with stray punctuation ("기능,", "기능)") is read as
// the kind it starts with, an unknown one as 기타, so the summary rows group the same way.
const KINDS = ["기능", "버그", "자동검사수정", "리팩터링", "설정", "규칙", "문서", "조사", "기타"];
const taskKind = (word) => KINDS.find((kind) => String(word || "").startsWith(kind)) || "기타";

function parseMark(args) {
  if (args[0] === "CI" && ["초록", "빨강"].includes(args[1]))
    return { ev: "CI", result: args[1], ...(args[2] ? { at: args[2] } : {}) };
  if (args[0] === "작업") return { ev: "Task", kind: taskKind(args[1]), name: args.slice(2).join(" ") || "이름 없음" };
  return { ev: "Mark", phase: args.join(" ").trim() || "이름 없음" };
}

const ms = (iso) => Date.parse(iso);
const r1 = (sec) => Math.round(sec * 10) / 10;

// A set of [start, end] intervals merged where they overlap, in order.
function merge(intervals) {
  const merged = [];
  for (const [s, e] of [...intervals].sort((a, b) => a[0] - b[0])) {
    const cur = merged[merged.length - 1];
    if (cur && s <= cur[1]) cur[1] = Math.max(cur[1], e);
    else merged.push([s, e]);
  }
  return merged;
}

// Total length of a set of [start, end] intervals, overlaps counted once.
function unionMs(intervals) {
  return merge(intervals).reduce((sum, [s, e]) => sum + e - s, 0);
}

function overlapMs(intervals, a, b) {
  return intervals.reduce((sum, [s, e]) => sum + Math.max(0, Math.min(b, e) - Math.max(a, s)), 0);
}

function summarize(events) {
  const pre = {};
  const calls = []; // finished tool calls: {s, e, cat, ok}
  const turns = [];
  const marks = [];
  const tasks = [];
  const cis = [];
  const gate = {};
  const steps = [];
  const bgStarts = [];
  const bgEnds = {};
  const prompts = []; // when each turn began and what began it
  let restored = 0;
  let open = null;
  let openKind = null;
  let stopAt = null;
  let lastStop = null;
  let waiting = 0;
  let bgWaiting = 0;
  let remoteWaiting = 0;

  const closeTurn = (end, stop, cut) => {
    turns.push({
      s: ms(open),
      e: ms(end),
      start: open,
      output: stop.output || 0,
      context: stop.context || 0,
      cut,
      kind: openKind,
    });
    open = null;
  };

  for (const e of events) {
    if (e.ev === "PreToolUse") pre[e.id] = e;
    else if (e.ev === "PostToolUse" && pre[e.id]) {
      const p = pre[e.id];
      calls.push({ id: e.id, s: ms(p.t), e: ms(e.t), cat: p.cat, also: p.also || [], ok: e.ok !== false, size: e.size || 0 });
      delete pre[e.id];
    } else if (e.ev === "UserPromptSubmit") {
      const kind = e.kind || "사람"; // lines written before kinds were kept are people's messages
      if (open) closeTurn(e.t, e.prev || {}, true); // a message sent while Claude was still answering
      // A gap ended by a person is waiting on the user, one ended by a notification is waiting on a
      // background task, one ended by a remote notification is mostly waiting on CI or review; hook
      // feedback follows the turn at once.
      if (stopAt && kind === "사람") waiting += (ms(e.t) - ms(stopAt)) / 1000;
      if (stopAt && kind === "알림") bgWaiting += (ms(e.t) - ms(stopAt)) / 1000;
      if (stopAt && kind === "원격알림") remoteWaiting += (ms(e.t) - ms(stopAt)) / 1000;
      open = e.t;
      openKind = kind;
      prompts.push({ at: ms(e.t), kind });
      stopAt = null;
    } else if (e.ev === "Stop" && open) {
      closeTurn(e.t, e, false);
      stopAt = e.t;
      lastStop = e;
    } else if (e.ev === "Stop" && stopAt) {
      // A Stop hook's feedback: Claude went on from the last Stop with no new prompt. This Stop's
      // tokens count from the same prompt as the last one, so the output is the difference.
      open = stopAt;
      openKind = "훅피드백";
      const output = typeof lastStop.output === "number" ? (e.output || 0) - lastStop.output : e.output;
      closeTurn(e.t, { output: Math.max(0, output || 0), context: e.context }, false);
      stopAt = e.t;
      lastStop = e;
    } else if (e.ev === "Mark") marks.push(e);
    else if (e.ev === "Task") tasks.push(e);
    else if (e.ev === "CI") cis.push(e);
    else if (e.ev === "BgStart") bgStarts.push(e);
    else if (e.ev === "LogStart") restored += e.restored || 0;
    else if (e.ev === "BgEnd") bgEnds[e.id] ||= e;
    else if (e.ev === "GateStep") {
      steps.push(e);
      const g = (gate[e.step] ||= { count: 0, fails: 0, sec: 0 });
      g.count += 1;
      g.fails += e.ok === false ? 1 : 0;
      g.sec = r1(g.sec + e.sec);
    }
  }
  const end = events.length ? events[events.length - 1].t : null;
  if (open) closeTurn(end, {}, false);
  const endMs = end ? ms(end) : 0;

  // Gaps in a turn when no tool ran. One longer than PAUSE_SEC is not thinking but a stop - a usage limit,
  // a restarted worker, a night - and counts as 멈춤, out of the working time.
  const holesOf = (turn) => {
    const inTurn = calls.filter((c) => c.s >= turn.s && c.s <= turn.e);
    const clipped = inTurn.map((c) => [Math.max(c.s, turn.s), Math.min(c.e, turn.e)]).filter(([s, e]) => e > s);
    let cursor = turn.s;
    const holes = [];
    for (const [s, e] of merge(clipped)) {
      if (s > cursor) holes.push([cursor, s]);
      cursor = Math.max(cursor, e);
    }
    if (turn.e > cursor) holes.push([cursor, turn.e]);
    return holes;
  };
  const isPause = ([s, e]) => e - s > PAUSE_SEC * 1000;
  const pauses = turns.flatMap((turn) => holesOf(turn).filter(isPause));
  const working = [];
  for (const turn of turns) {
    let cursor = turn.s;
    for (const [s, e] of pauses.filter(([s, e]) => s >= turn.s && e <= turn.e)) {
      if (s > cursor) working.push([cursor, s]);
      cursor = e;
    }
    if (turn.e > cursor) working.push([cursor, turn.e]);
  }

  // A mark before any other work in its turn counts from the turn's start, as the turn table does for tasks.
  const snap = (x) => {
    const turn = turns.find((u) => x >= u.s && x <= u.e);
    if (!turn) return x;
    return calls.some((c) => c.s >= turn.s && c.e <= x && c.cat !== "시간 기록") ? x : turn.s;
  };
  // Planning before the task mark: when no task is open - none yet, or the last one ended with its merge
  // request - a person's message starts the next task's work. A task mark after it takes that time over
  // (as its 계획) instead of leaving it on "작업 없음" or on the task before.
  const mergeRequestAfter = (from, to) => {
    const m = marks.find((x) => x.phase === "병합요청" && ms(x.t) >= from && ms(x.t) < to);
    return m ? ms(m.t) : null;
  };
  const taskStarts = tasks.map((task, i) => {
    const at = snap(ms(task.t));
    const openFrom = i === 0 ? -Infinity : mergeRequestAfter(ms(tasks[i - 1].t), ms(task.t));
    const first = openFrom === null ? null : prompts.find((p) => p.kind === "사람" && p.at >= openFrom && p.at < at);
    return first ? { name: task.name, at: first.at, marked: at } : { name: task.name, at };
  });
  const taskOf = (x) => {
    const last = taskStarts.filter((task) => task.at <= x).pop();
    return last ? last.name : "작업 없음";
  };
  const catsIn = (a, b) => {
    const cats = {};
    for (const c of calls.filter((c) => c.s >= a && c.s < b)) cats[c.cat] = r1((cats[c.cat] || 0) + (c.e - c.s) / 1000);
    return cats;
  };

  const turnRows = [];
  const gaps = {};
  const addGap = (label, sec, size) => {
    const g = (gaps[label] ||= { count: 0, sec: 0, max: 0, sizeSum: 0 });
    g.count += 1;
    g.sec = r1(g.sec + sec);
    g.max = Math.max(g.max, r1(sec));
    g.sizeSum += size;
  };
  turns.forEach((turn, i) => {
    const inTurn = calls.filter((c) => c.s >= turn.s && c.s <= turn.e);
    const clip = (a, b) => inTurn.map((c) => [Math.max(c.s, a), Math.min(c.e, b)]).filter(([s, e]) => e > s);
    // A task mark splits the turn only once other work in the turn has finished before it -
    // a mark at the start of a turn just names the turn's task.
    const cuts = taskStarts.map((k) => k.at).filter((x) => x > turn.s && x < turn.e);
    const bounds = [turn.s, ...cuts, turn.e];
    for (let j = 0; j + 1 < bounds.length; j++) {
      const [a, b] = [bounds[j], bounds[j + 1]];
      const last = j + 2 === bounds.length;
      const mine = inTurn.filter((c) => c.s >= a && (last ? c.s <= b : c.s < b));
      const cats = {};
      for (const c of mine) cats[c.cat] = r1((cats[c.cat] || 0) + (c.e - c.s) / 1000);
      const pause = r1(overlapMs(pauses, a, b) / 1000);
      const sec = r1((b - a) / 1000 - pause);
      const tools = r1(unionMs(clip(a, b)) / 1000);
      turnRows.push({
        n: bounds.length > 2 ? `${i + 1}-${j + 1}` : i + 1,
        start: new Date(a).toISOString(),
        sec,
        tools,
        think: r1(sec - tools),
        pause,
        output: last ? turn.output : 0,
        context: last ? turn.context : 0,
        task: taskOf(a),
        fails: mine.filter((c) => !c.ok).length,
        cats,
        cut: last && turn.cut,
        kind: turn.kind,
      });
    }
    // Thinking and answering time, by what came just before it: the user's message, a tool's result, or
    // (after the last tool) the final answer.
    for (const [s, e] of holesOf(turn)) {
      if (isPause([s, e])) {
        addGap("멈춤", (e - s) / 1000, 0);
        continue;
      }
      const before = inTurn.filter((c) => c.e <= s).sort((x, y) => x.e - y.e).pop();
      const label = !before ? (e === turn.e ? "도구 없는 턴" : "턴 시작") : e === turn.e ? "마지막 답변" : `${before.cat} 뒤`;
      addGap(label, (e - s) / 1000, before ? before.size : 0);
    }
  });
  for (const g of Object.values(gaps)) {
    g.size = Math.round(g.sizeSum / g.count);
    delete g.sizeSum;
  }

  const categoryRows = {};
  for (const c of calls) {
    const row = (categoryRows[c.cat] ||= { count: 0, fails: 0, sec: 0 });
    row.count += 1;
    row.fails += c.ok ? 0 : 1;
    row.sec = r1(row.sec + (c.e - c.s) / 1000);
  }

  const taskRows = [];
  for (const turn of turnRows) {
    let row = taskRows.find((r) => r.name === turn.task);
    if (!row) {
      const k = tasks.find((x) => x.name === turn.task);
      row = { name: turn.task, kind: k ? k.kind : "-", turns: 0, sec: 0, think: 0, tools: 0, fails: 0, pause: 0, output: 0, context: 0 };
      taskRows.push(row);
    }
    row.turns += 1;
    row.sec = r1(row.sec + turn.sec);
    row.pause = r1(row.pause + turn.pause);
    row.output += turn.output;
    row.context = Math.max(row.context, turn.context);
    row.think = r1(row.think + turn.think);
    row.tools = r1(row.tools + turn.tools);
    row.fails += turn.fails;
  }

  // Phases per task: a task mark starts its phases over, and its time before the first phase mark is
  // "단계 없음". Only working time counts, as everywhere else.
  const phases = [];
  const spans = [{ name: "작업 없음", at: events.length ? ms(events[0].t) : 0 }, ...taskStarts];
  spans.forEach((span, i) => {
    const b = i + 1 < spans.length ? spans[i + 1].at : endMs;
    const own = marks.map((m) => ({ phase: m.phase, at: snap(ms(m.t)) })).filter((m) => m.at >= span.at && m.at < b);
    // A task that took over the planning before its mark: 계획 until the mark, then 단계 없음 until the first phase.
    const start = span.marked
      ? [{ phase: "계획", at: span.at }, { phase: "단계 없음", at: span.marked, implicit: true }]
      : [{ phase: "단계 없음", at: span.at, implicit: true }];
    const points = [...start, ...own].sort((x, y) => x.at - y.at);
    let prev = null;
    points.forEach((p, j) => {
      const q = j + 1 < points.length ? points[j + 1].at : b;
      const sec = r1(overlapMs(working, p.at, q) / 1000);
      if (p.implicit && sec === 0) return;
      if (prev && prev.phase === p.phase) {
        prev.sec = r1(prev.sec + sec);
        for (const [cat, t] of Object.entries(catsIn(p.at, q))) prev.cats[cat] = r1((prev.cats[cat] || 0) + t);
        return;
      }
      prev = { task: span.name, phase: p.phase, sec, cats: catsIn(p.at, q) };
      phases.push(prev);
    });
  });

  // Background tasks run from their call until their notification (or TaskStop, or the end of the log).
  const bgRange = (b) => {
    const call = calls.find((c) => c.id === b.call);
    return [call ? call.s : ms(b.t), bgEnds[b.id] ? ms(bgEnds[b.id].t) : endMs];
  };
  const background = {};
  for (const b of bgStarts) {
    const [a, z] = bgRange(b);
    const busy = overlapMs(working, a, z) / 1000;
    const row = (background[b.cat || "기타 명령"] ||= { count: 0, sec: 0, busy: 0, idle: 0 });
    row.count += 1;
    row.sec = r1(row.sec + (z - a) / 1000);
    row.busy = r1(row.busy + busy);
    row.idle = r1(row.idle + (z - a) / 1000 - busy);
  }

  // Gate runs: each gate call (until its background task ends, if it ran in the background) with the
  // steps check.py wrote meanwhile; steps outside any call are grouped into runs of their own.
  const bgEndOf = {};
  for (const b of bgStarts) bgEndOf[b.call] = bgRange(b)[1];
  const callRuns = calls
    .filter((c) => c.cat === "전체 게이트")
    .map((c) => ({ s: c.s, e: Math.max(c.e, bgEndOf[c.id] || 0), ok: c.ok, call: c, steps: [] }));
  const runs = [...callRuns];
  let loose = null;
  for (const st of steps) {
    const x = ms(st.t);
    const run = callRuns.find((r) => x >= r.s && x <= r.e);
    if (run) {
      run.steps.push(st);
      continue;
    }
    const from = x - st.sec * 1000;
    if (!loose || loose.steps.some((p) => p.step === st.step) || from - loose.e > 120000) {
      loose = { s: from, e: x, ok: true, call: null, steps: [] };
      runs.push(loose);
    }
    loose.steps.push(st);
    loose.e = x;
  }
  // check.py always writes its steps, so a "gate" call without any never got to run it.
  const realRuns = runs.filter((run) => run.steps.length).sort((a, b) => a.s - b.s);

  const SINCE = ["골든 갱신", "서식 자동 수정", "편집"];
  const sinceLabels = (cats) =>
    new Set(cats.map((cat) => (SINCE.includes(cat) ? cat : group(cat) === "편집" ? "편집" : null)).filter(Boolean));
  const result = (run) => {
    const failed = run.steps.filter((st) => st.ok === false).map((st) => st.step);
    const ok = run.steps.length ? !failed.length : run.ok;
    const text = ok ? "통과" : failed.length ? `실패(${failed.join(", ")})` : "실패";
    return run.kind === "빠른" ? `빠른 ${text}` : text;
  };
  const gateRuns = [];
  const seen = {};
  realRuns.forEach((run, i) => {
    run.kind = run.steps.some((st) => st.step === "pytest(빠른)") ? "빠른" : "전체";
    run.task = taskOf(run.s);
    const prev = realRuns.slice(0, i).filter((r) => r.task === run.task).pop();
    let since = "-";
    if (prev) {
      const counts = {};
      const between = calls.filter((c) => c.s >= prev.e && c.s < run.s && c !== run.call);
      const lists = [...between.map((c) => [c.cat, ...c.also]), run.call ? run.call.also : []];
      for (const cats of lists) for (const label of sinceLabels(cats)) counts[label] = (counts[label] || 0) + 1;
      since = SINCE.filter((label) => counts[label]).map((label) => `${label} ${counts[label]}`).join(", ") || "없음";
    }
    const key = `${run.task}\n${run.kind}`;
    seen[key] = (seen[key] || 0) + 1;
    gateRuns.push({ task: run.task, kind: run.kind, n: seen[key], sec: r1((run.e - run.s) / 1000), prev: prev ? result(prev) : "-", since });
  });

  for (const row of taskRows) row.gates = gateRuns.filter((g) => g.task === row.name).length;

  // Expected green against the first CI result marked after the task started (and before the next task).
  const etas = [];
  tasks.forEach((task, i) => {
    if (!task.eta) return;
    const next = i + 1 < tasks.length ? ms(tasks[i + 1].t) : Infinity;
    const ci = cis.find((c) => ms(c.t) >= ms(task.t) && ms(c.t) < next);
    const actual = ci ? ci.at || ci.t : null;
    etas.push({
      task: task.name,
      kind: task.kind,
      eta: task.eta,
      actual,
      diff: actual ? r1((ms(actual) - ms(task.eta)) / 1000) : null,
      result: ci ? ci.result : "-",
    });
  });

  return {
    start: events.length ? events[0].t : null,
    etas,
    end,
    waiting: r1(waiting),
    bgWaiting: r1(bgWaiting),
    remoteWaiting: r1(remoteWaiting),
    pause: r1(unionMs(pauses) / 1000),
    restored,
    background,
    gateRuns,
    unfinished: Object.keys(pre).length,
    turns: turnRows,
    tasks: taskRows,
    categories: categoryRows,
    gate,
    phases,
    gaps,
  };
}

function dur(sec) {
  const whole = Math.round(sec);
  if (whole >= 60) return `${Math.floor(whole / 60)}분 ${whole % 60}초`;
  return Number.isInteger(sec) ? `${sec}초` : `${sec.toFixed(1)}초`;
}

const k = (n) => (n >= 1000 ? `${Math.round(n / 1000)}k` : String(n));

const top = (cats) =>
  Object.entries(cats)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 3)
    .map(([cat, sec]) => `${cat} ${dur(sec)}`)
    .join(", ") || "-";

const RESTORED = (n) =>
  `**기록 복원:** 기록 파일이 없어(컨테이너가 바뀌는 등) 대화 기록에서 앞 ${n}턴을 되살렸다 - 그 턴의 게이트 단계와 백그라운드는 없다.`;

// The fixed summary of one task for its merge request and #237: one row, the same columns every time.
// The person adds only why it took long.
function summaryTable(s, name) {
  const named = s.tasks.filter((r) => r.name !== "작업 없음");
  const row = name ? s.tasks.find((r) => r.name === name) : named[named.length - 1] || s.tasks[s.tasks.length - 1];
  if (!row) return "기록 없음\n";
  const record = s.restored ? `복원 ${s.restored}턴` : "온전";
  return [
    "| 작업 | 유형 | 턴 | 실작업 시간 | 멈춤 | 게이트 | 출력 토큰 | 최대 맥락 | 기록 |",
    "|---|---|---|---|---|---|---|---|---|",
    `| ${row.name} | ${row.kind} | ${row.turns} | ${dur(row.sec)} | ${dur(row.pause || 0)} | ${row.gates || 0} | ` +
      `${k(row.output || 0)} | ${k(row.context || 0)} | ${record} |`,
    "",
    "오래 걸린 이유: ",
    "",
  ].join("\n");
}

const STARTED_BY = { 알림: " (알림)", 원격알림: " (원격)", 훅피드백: " (훅)" };

function format(s) {
  const out = [
    `기간: ${kst(s.start)} ~ ${kst(s.end)} (KST)`,
    `사용자 대기: ${dur(s.waiting)} / 백그라운드 대기: ${dur(s.bgWaiting || 0)} / ` +
      `원격 알림 대기: ${dur(s.remoteWaiting || 0)} / ` +
      `끝나지 않은 도구 호출(거부·중단): ${s.unfinished}`,
    `멈춤(턴 안에서 도구 없이 ${PAUSE_SEC / 60}분 넘은 공백, 작업 시간에서 뺐다): ${dur(s.pause || 0)}`,
    ...(s.restored ? ["", RESTORED(s.restored)] : []),
    "",
    "**작업별**",
    "",
    "| 작업 | 유형 | 턴 | 걸린 시간 | 생각·답변 | 도구 | 실패 | 멈춤 |",
    "|---|---|---|---|---|---|---|---|",
    ...s.tasks.map(
      (r) =>
        `| ${r.name} | ${r.kind} | ${r.turns} | ${dur(r.sec)} | ${dur(r.think)} | ${dur(r.tools)} | ${r.fails} | ${dur(r.pause || 0)} |`,
    ),
  ];
  if (s.phases.length) {
    out.push(
      "",
      '**작업별 단계** (사용자 대기 제외, 작업의 첫 단계 표시 전은 "단계 없음")',
      "",
      "| 작업 | 단계 | 시간 | 주요 도구 |",
      "|---|---|---|---|",
      ...s.phases.map((p) => `| ${p.task} | ${p.phase} | ${dur(p.sec)} | ${top(p.cats)} |`),
    );
  }
  out.push(
    "",
    "**턴별** (사용자 메시지부터 답을 마칠 때까지, `+`는 답하는 도중 새 메시지가 와서 나뉜 턴, " +
      "(알림)은 백그라운드 작업의 알림, (원격)은 PR 활동 같은 원격 알림, (훅)은 정지 훅 피드백으로 시작한 턴)",
    "",
    "| 턴 | 작업 | 시작(KST) | 걸린 시간 | 생각·답변 | 도구 | 실패 | 맥락 | 출력 토큰 | 주요 도구 |",
    "|---|---|---|---|---|---|---|---|---|---|",
    ...s.turns.map(
      (r) =>
        `| ${r.n}${r.cut ? "+" : ""}${STARTED_BY[r.kind] || ""} | ${r.task} | ${kst(r.start).slice(11)} | ${dur(r.sec)} | ` +
        `${dur(r.think)} | ${dur(r.tools)} | ${r.fails} | ${k(r.context)} | ${r.output} | ${top(r.cats)} |`,
    ),
    "",
    "**분류별**",
    "",
    "| 묶음 | 분류 | 횟수 | 실패 | 합계 | 평균 |",
    "|---|---|---|---|---|---|",
    ...Object.entries(s.categories)
      .sort((a, b) => b[1].sec - a[1].sec)
      .map(([cat, c]) => `| ${group(cat)} | ${cat} | ${c.count} | ${c.fails} | ${dur(c.sec)} | ${dur(r1(c.sec / c.count))} |`),
  );
  const gaps = Object.entries(s.gaps || {});
  if (gaps.length) {
    out.push(
      "",
      "**생각·답변 나눔** (도구가 돌지 않은 시간을 바로 앞의 일로 묶는다, 앞 출력 = 그 도구가 돌려준 글자 수 평균)",
      "",
      "| 바로 앞 | 횟수 | 합계 | 평균 | 가장 긴 | 앞 출력 |",
      "|---|---|---|---|---|---|",
      ...gaps
        .sort((a, b) => b[1].sec - a[1].sec)
        .map(([label, g]) => `| ${label} | ${g.count} | ${dur(g.sec)} | ${dur(r1(g.sec / g.count))} | ${dur(g.max)} | ${g.size} |`),
    );
  }
  const gate = Object.entries(s.gate);
  if (gate.length) {
    out.push("", "**게이트 단계별**", "", "| 단계 | 횟수 | 실패 | 합계 | 평균 |", "|---|---|---|---|---|");
    out.push(...gate.map(([step, g]) => `| ${step} | ${g.count} | ${g.fails} | ${dur(g.sec)} | ${dur(r1(g.sec / g.count))} |`));
  }
  const runs = s.gateRuns || [];
  if (runs.length) {
    out.push(
      "",
      "**게이트 회차** (회차는 그 작업 안에서 전체/빠른 따로, 그 사이 = 직전 게이트가 끝난 뒤 이 게이트까지)",
      "",
      "| 작업 | 회차 | 시간 | 직전 결과 | 그 사이 있었던 일 |",
      "|---|---|---|---|---|",
      ...runs.map((g) => `| ${g.task} | ${g.kind} ${g.n} | ${dur(g.sec)} | ${g.prev} | ${g.since} |`),
    );
  }
  const etas = s.etas || [];
  if (etas.length) {
    const clock = (iso) => (iso ? kst(iso).slice(11) : "-");
    const signed = (sec) => (sec === null ? "-" : `${sec < 0 ? "-" : "+"}${dur(Math.abs(sec))}`);
    out.push(
      "",
      "**예상 초록 시각** (KST, 작업 표시 + 유형 기준값 + CI, 차이 = 실제 - 예상)",
      "",
      "| 작업 | 유형 | 예상 | 실제 | 차이 | 결과 |",
      "|---|---|---|---|---|---|",
      ...etas.map((r) => `| ${r.task} | ${r.kind} | ${clock(r.eta)} | ${clock(r.actual)} | ${signed(r.diff)} | ${r.result} |`),
    );
  }
  const bg = Object.entries(s.background || {});
  if (bg.length) {
    out.push(
      "",
      "**백그라운드** (호출부터 알림·멈춤까지, 다른 일 = 그동안 Claude가 턴 안에 있던 시간)",
      "",
      "| 분류 | 횟수 | 실제로 돈 시간 | 그동안 다른 일 | 기다리기만 |",
      "|---|---|---|---|---|",
      ...bg.map(([cat, b]) => `| ${cat} | ${b.count} | ${dur(b.sec)} | ${dur(b.busy)} | ${dur(b.idle)} |`),
    );
  }
  return out.join("\n") + "\n";
}

function readLog(file) {
  return fs
    .readFileSync(file, "utf8")
    .split("\n")
    .filter((l) => l.trim())
    .map((l) => {
      try {
        return JSON.parse(l);
      } catch {
        return null;
      }
    })
    .filter(Boolean);
}

function append(file, line) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.appendFileSync(file, JSON.stringify(line) + "\n");
}

function readFrom(file, offset) {
  const size = fs.statSync(file).size;
  const fd = fs.openSync(file, "r");
  try {
    const buf = Buffer.alloc(Math.max(0, size - offset));
    fs.readSync(fd, buf, 0, buf.length, offset);
    return buf.toString("utf8");
  } finally {
    fs.closeSync(fd);
  }
}

const REMINDER =
  "작업시간 기록: 작업 표시 없이 편집을 시작했다. 새 작업이면 먼저 " +
  '`node .claude/hooks/time-log.cjs mark 작업 <유형> "#이슈 제목"`을 찍는다(time-log 스킬). 이어지는 작업이면 무시한다.';

// Where an edit-tool call or an editing shell command writes. null = unknown (counted as the repository).
function writeTargets(tool, input) {
  if (tool !== "Bash") {
    const file = input && (input.file_path || input.notebook_path);
    return file ? [String(file)] : null;
  }
  const cmd = String((input && input.command) || "");
  if (/python3?\s+-\s*<</.test(cmd)) return null;
  const words = (s) =>
    s
      .trim()
      .split(/\s+/)
      .filter((w) => w && !w.startsWith("-"))
      .map((w) => w.replace(/^['"]|['"]$/g, ""));
  const targets = [];
  for (const m of cmd.matchAll(/(?<![<>&\d])\d?>>?\s*(?!&)([^\s;&|<>()]+)/g)) targets.push(m[1].replace(/^['"]|['"]$/g, ""));
  for (const part of cmd.split(/[;&|\n]+|\$\(|\)/)) {
    const m = part.match(/^\s*(?:sudo\s+)?(tee|rm|cp|mv|sed)\s+(.*)$/);
    if (!m) continue;
    const args = words(m[2].replace(/<<-?\s*\S+|>>?\s*\S+/g, ""));
    if (m[1] === "sed" && !/(^|\s)-i/.test(m[2])) continue;
    if (m[1] === "tee" || m[1] === "rm") targets.push(...args);
    else if (args.length) targets.push(args[args.length - 1]);
  }
  const real = targets.filter((x) => x !== "/dev/null" && !x.startsWith("/dev/fd/"));
  return targets.length ? real : null;
}

// True when the edit touches the repository: a relative or $-path counts as inside, an absolute one by prefix.
function editsProject(tool, input, root) {
  const targets = writeTargets(tool, input);
  if (!targets) return true;
  const base = path.resolve(root);
  return targets.some((x) => {
    if (!path.isAbsolute(x)) return !x.startsWith("~");
    const abs = path.resolve(x);
    return abs === base || abs.startsWith(base + path.sep);
  });
}

// After an edit in the repository: a reminder (once) when no task is open - none was marked yet, or the last one
// ended with its merge request. Without it the time lands on "작업 없음" or on the previous task.
function reminder(input, file) {
  if (input.hook_event_name !== "PostToolUse" || group(classify(String(input.tool_name || ""), input.tool_input)) !== "편집")
    return null;
  const root = process.env.CLAUDE_PROJECT_DIR || input.cwd || process.cwd();
  if (!editsProject(String(input.tool_name || ""), input.tool_input, root)) return null;
  const events = fs.existsSync(file) ? readLog(file) : [];
  const lastIndex = (pred) => events.reduce((found, e, i) => (pred(e) ? i : found), -1);
  const task = lastIndex((e) => e.ev === "Task");
  const ended = lastIndex((e) => e.ev === "Mark" && e.phase === "병합요청");
  const reminded = lastIndex((e) => e.ev === "Reminder");
  if ((task >= 0 && ended < task) || reminded > Math.max(task, ended)) return null;
  append(file, { t: new Date().toISOString(), ev: "Reminder" });
  return { hookSpecificOutput: { hookEventName: "PostToolUse", additionalContext: REMINDER } };
}

// The log lives in the checkout, so a new container (the session resumed elsewhere) starts without it while
// the transcript comes back. Rebuild what the transcript holds: turns with their tokens, tool calls in their
// categories, and the marks run from Bash. Gate steps and background tasks are not in it and stay lost.
// `closeLast`: the hook event is a new prompt, so the last restored turn has ended.
function restore(text, closeLast) {
  const out = [];
  let offset = 0;
  let turn = null; // {lines, last}
  const stop = () => {
    if (turn) out.push({ t: turn.last, ev: "Stop", ...turnTokens(turn.lines.join("\n")) });
    turn = null;
  };
  for (const raw of text.split("\n")) {
    const at = offset;
    offset += Buffer.byteLength(raw) + 1;
    let e;
    try {
      e = JSON.parse(raw);
    } catch {
      continue;
    }
    if (!e || e.isSidechain || !e.timestamp || !["user", "assistant"].includes(e.type)) continue;
    const content = e.message && e.message.content;
    const blocks = Array.isArray(content) ? content : [];
    if (e.type === "user" && !e.isMeta && !e.isCompactSummary && !blocks.some((b) => b.type === "tool_result")) {
      stop();
      const prompt = typeof content === "string" ? content : blocks.map((b) => b.text || "").join("");
      out.push({ t: e.timestamp, ev: "UserPromptSubmit", kind: promptKind(prompt), off: at });
      turn = { lines: [], last: e.timestamp };
      continue;
    }
    if (!turn) continue;
    turn.lines.push(raw);
    turn.last = e.timestamp;
    for (const b of blocks) {
      if (b.type === "tool_use") {
        const [cat, ...also] = categories(String(b.name || ""), b.input);
        out.push({ t: e.timestamp, ev: "PreToolUse", tool: b.name, cat, ...(also.length ? { also } : {}), id: b.id });
        const command = b.name === "Bash" && b.input ? String(b.input.command || "") : "";
        for (const m of command.matchAll(/time-log\.cjs\s+mark\s+([^\n;&|]*)/g)) {
          const args = [...m[1].matchAll(/"([^"]*)"|'([^']*)'|(\S+)/g)].map((x) => x[1] ?? x[2] ?? x[3]);
          out.push({ t: e.timestamp, ...parseMark(args) });
        }
      } else if (b.type === "tool_result") {
        out.push({ t: e.timestamp, ev: "PostToolUse", id: b.tool_use_id, ok: !b.is_error, size: JSON.stringify(b.content || "").length });
      }
    }
  }
  if (closeLast) stop();
  return out;
}

function hook(input, dir) {
  const line = record(input, new Date().toISOString());
  if (!line) return null;
  const file = logFile(dir, input.session_id);
  const transcript = input.transcript_path;
  if (!fs.existsSync(file) && transcript && fs.existsSync(transcript) && fs.statSync(transcript).size > 0) {
    const events = restore(fs.readFileSync(transcript, "utf8"), line.ev === "UserPromptSubmit");
    const turns = events.filter((e) => e.ev === "UserPromptSubmit").length;
    if (turns) {
      for (const e of events) append(file, e);
      append(file, { t: line.t, ev: "LogStart", restored: turns });
    }
  }
  if (line.ev === "UserPromptSubmit" && transcript && fs.existsSync(transcript)) {
    line.off = fs.statSync(transcript).size;
    // A prompt while the last turn has no Stop yet: that turn is cut here, keep its tokens on this line.
    const events = fs.existsSync(file) ? readLog(file) : [];
    const last = events.filter((e) => e.ev === "UserPromptSubmit" || e.ev === "Stop").pop();
    if (last && last.ev === "UserPromptSubmit" && typeof last.off === "number") {
      line.prev = turnTokens(readFrom(transcript, last.off));
    }
  }
  if (line.ev === "Stop" && transcript && fs.existsSync(transcript) && fs.existsSync(file)) {
    const prompt = readLog(file)
      .filter((e) => e.ev === "UserPromptSubmit")
      .pop();
    if (prompt && typeof prompt.off === "number") Object.assign(line, turnTokens(readFrom(transcript, prompt.off)));
  }
  append(file, line);
  for (const extra of backgroundLines(input, line.t)) {
    if (extra.ev === "BgStart") {
      const call = readLog(file).find((e) => e.ev === "PreToolUse" && e.id === extra.call);
      extra.cat = call ? call.cat : "기타 명령";
    }
    append(file, extra);
  }
  return reminder(input, file);
}

function main(argv, env) {
  const dir = logDir(env);
  if (argv[0] === "mark") {
    const line = { t: new Date().toISOString(), ...parseMark(argv.slice(1)) };
    const expected = line.ev === "Task" && eta(line.kind, line.t);
    if (expected) {
      line.eta = expected.green;
      const work = expected.sec - CI_SEC;
      const utc = expected.green.slice(0, 19) + "Z";
      process.stdout.write(`예상 초록 ${kst(utc).slice(11)} KST (${utc}, 작업 ${dur(work)} + CI ${dur(CI_SEC)})\n`);
    }
    append(latestLog(dir) || logFile(dir, "manual"), line);
    return;
  }
  if (argv[0] === "summary") {
    const file = latestLog(dir);
    process.stdout.write(file ? summaryTable(summarize(readLog(file)), argv.slice(1).join(" ")) : "기록 없음\n");
    return;
  }
  if (argv[0] === "report") {
    const file = argv[1] || latestLog(dir);
    process.stdout.write(file ? format(summarize(readLog(file))) : "기록 없음\n");
    return;
  }
  let raw = "";
  process.stdin.setEncoding("utf8");
  process.stdin.on("data", (chunk) => (raw += chunk));
  process.stdin.on("end", () => {
    try {
      const output = hook(JSON.parse(raw || "{}"), dir);
      if (output) process.stdout.write(JSON.stringify(output));
    } catch {
      /* never block a tool call or a prompt because of this hook */
    }
  });
}

if (require.main === module) main(process.argv.slice(2), process.env);

module.exports = {
  kst,
  categories,
  classify,
  editsProject,
  group,
  turnTokens,
  record,
  promptKind,
  backgroundLines,
  parseMark,
  eta,
  summarize,
  format,
  summaryTable,
  restore,
  dur,
  logFile,
  latestLog,
};
