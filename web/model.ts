import { ref, computed, watchEffect, h } from "vue";
import { icons } from "./icons.js";
export const Icon = (p: { i: string }) =>
  h("span", {
    class: "icon",
    innerHTML: (icons as Record<string, string>)[p.i] || "",
  });
export type Slot = { startTime: string; endTime: string; id?: string };
export type Item = {
  id: string;
  version: number;
  title: string;
  kind: string;
  area: string;
  module: string;
  group: number;
  phase: string;
  number: string;
  month: string;
  parent: string;
  date: string;
  due: string;
  slots: Slot[];
  started: string;
  done: string;
  created: string;
  status: string;
  legacy: boolean;
  calendarOnly?: boolean;
  repeat: string;
  notes: string;
  goal: string;
  subcategory: string;
  priority: string;
  deleted: boolean;
  pinned: boolean;
  order: number;
  estimate: number;
  feedback?: string;
  calendarKind?: string;
  recipient: string;
  bookAccount?: string;
  bookCategory?: string;
  cents: number | null;
};
export const areas: Record<string, string> = {
    work: "工作",
    life: "生活",
    shop: "购物",
  },
  groups: Record<string, string[]> = {
    W1: ["PRD 阶段", "设计阶段", "开发阶段", "测试阶段"],
    W2: ["数据分析", "知识库维护", "周报复盘", "其他任务"],
    W3: ["软件技巧", "AI 自动化"],
  },
  phases = [
    "未开始",
    "PRD 中",
    "PRD 待评",
    "设计稿待评",
    "技术方案待评",
    "待排期",
    "开发中",
    "测试中",
    "已上线",
  ];
export const page = ref(0),
  view = ref(1),
  project = ref(""),
  month = ref(""),
  q = ref(""),
  db = ref<Item[]>([]),
  theme = ref(
    +(
      localStorage.zhAppearance ??
      (localStorage.fusionTheme === "1" ? "1" : "3")
    ),
  ),
  collapsed = ref(false),
  busy = ref(false),
  notice = ref(""),
  error = ref(""),
  draft = ref<Item>(),
  dialog = ref<HTMLDialogElement>(),
  opened = ref<string[]>([]),
  selected = ref(""),
  dragging = ref<Item>();
export const date = (d = new Date()) =>
  new Date(+d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
export const today = ref(date()),
  shift = (s: string, n: number) => {
    let d = new Date(s + "T12:00");
    d.setDate(d.getDate() + n);
    return date(d);
  };
month.value = today.value.slice(0, 7);
export const dayOf = (x: Item) =>
  x.date ||
  x.due?.slice(0, 10) ||
  x.started?.slice(0, 10) ||
  x.done?.slice(0, 10) ||
  "";
export const all = computed(() =>
  db.value.filter(
    (x) =>
      !x.deleted &&
      (!x.parent || db.value.some((y) => y.id === x.parent && !y.deleted)),
  ),
);
export const calendar = computed(() =>
  all.value.filter((x) => x.kind === "task"),
);
export const tasks = computed(() => calendar.value.filter((x) => !x.legacy));
export const reqs = computed(() => all.value.filter((x) => x.kind === "req")),
  projects = computed(() => all.value.filter((x) => x.kind === "project"));
export const daily = computed(() =>
  calendar.value.filter(
    (x) =>
      x.date === today.value ||
      x.due?.startsWith(today.value) ||
      x.done?.startsWith(today.value) ||
      x.status === "doing",
  ),
);
export const pending = (xs: Item[]) => xs.filter((x) => x.status !== "done");
export const matches = (x: Item) =>
  [x.title, x.notes, x.number, x.subcategory, x.recipient]
    .join(" ")
    .toLowerCase()
    .includes(q.value.trim().toLowerCase());
export const parentOf = (x: Item) => all.value.find((y) => y.id === x.parent);
export const planned = (x: Item) =>
  [
    x.date?.slice(5).replace("-", "/"),
    ...(x.slots || []).map((s) => s.startTime + "–" + s.endTime),
  ]
    .filter(Boolean)
    .join(" ");
export const actual = (x: Item) =>
  [
    x.started && "开始 " + x.started.slice(5),
    x.done && "完成 " + x.done.slice(5),
  ]
    .filter(Boolean)
    .join("  ·  ");
export const tone = (i: number) => ({
  "--tone": "var(--" + ["b", "a", "d", "c"][i] + ")",
  "--ink": ["#7054a2", "#925025", "#4d5f80", "#19674f"][i],
});
let timer = 0,
  rev = -1;
export function toast(t: string) {
  notice.value = t;
  clearTimeout(timer);
  timer = window.setTimeout(() => (notice.value = ""), 3000);
}
export async function refresh() {
  const r = await fetch("/api/items");
  if (!r.ok) throw Error("读取失败");
  const d = await r.json();
  if (d.rev >= rev) {
    db.value = d.items;
    rev = d.rev;
  }
}
let chain = Promise.resolve();
export function run(
  action: string,
  x: Partial<Item>,
  patch?: Partial<Item>,
  source = "秩序",
) {
  const eventId = crypto.randomUUID(),
    data = JSON.stringify({
      action,
      id: x.id,
      version: x.version,
      source,
      item: patch || x,
      eventId,
    });
  const job = chain.then(async () => {
    busy.value = true;
    error.value = "";
    try {
      const r = await fetch("/api/items", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: data,
      });
      const v = await r.json();
      if (!r.ok) throw Error(v.error);
      await refresh();
      if (x.area === "shop") window.dispatchEvent(new Event("zhixu-change"));
      toast(
        action === "complete"
          ? "完成于 " + v.completedAt
          : action === "start"
            ? "开始于 " + v.startedAt
            : action === "undo"
              ? x.area === "shop"
                ? "已撤销购买，如已入账请核对原账单"
                : "已撤销完成"
              : action === "reset"
                ? "已取消开始，恢复待办"
                : "已保存到本机",
      );
      return true;
    } catch (e) {
      error.value = String(e);
      toast(error.value);
      await refresh().catch(() => {});
      return false;
    } finally {
      busy.value = false;
    }
  });
  chain = job.then(() => {});
  return job;
}
export const recipients = ["个人", "对象", "家人", "宠物"];
export const purchase = ref<Item>(),
  payDialog = ref<HTMLDialogElement>();
export const money = (n: number) => "¥" + (n / 100).toFixed(2);
export function toggle(x: Item) {
  if (x.status !== "done" && x.area === "shop") {
    purchase.value = x;
    error.value = "";
    payDialog.value?.showModal();
    return;
  }
  return run(x.status === "done" ? "undo" : "complete", x);
}
export function plus30(s: string) {
  const [h, m] = s.split(":").map(Number),
    n = Math.min(h * 60 + m + 30, 1440);
  return (
    String(Math.floor(n / 60)).padStart(2, "0") +
    ":" +
    String(n % 60).padStart(2, "0")
  );
}

export const edit = (x: Item, p: Partial<Item>) => run("edit", x, p);
export function open(x: Partial<Item> = {}) {
  const area = page.value === 3 ? "life" : page.value === 4 ? "shop" : "work";
  draft.value = JSON.parse(
    JSON.stringify({
      kind: "task",
      area,
      id: crypto.randomUUID(),
      version: 0,
      title: "",
      date: page.value === 0 ? today.value : "",
      module: page.value === 2 && view.value === 3 ? "W3" : "W2",
      group: page.value === 2 && view.value >= 2 ? 0 : 3,
      phase: "未开始",
      month: month.value,
      slots: [],
      due: "",
      parent: "",
      notes: "",
      recipient: "个人",
      repeat: "",
      ...x,
    }),
  );
  error.value = "";
  dialog.value?.showModal();
  setTimeout(() => dialog.value?.querySelector("input")?.focus(), 25);
}
export function route(n: number, k?: number) {
  page.value = n;
  if (k != null) view.value = k;
  q.value = "";
  selected.value = "";
  history.replaceState(null, "", "/fusion?page=" + n);
  document.querySelector("main")?.scrollTo(0, 0);
}
const modes = matchMedia("(prefers-color-scheme:dark)");
function paint() {
  localStorage.zhAppearance = String(theme.value);
  document.body.classList.toggle(
    "dark",
    [1, 4, 7].includes(theme.value) || (theme.value === 2 && modes.matches),
  );
}
watchEffect(paint);
modes.addEventListener("change", paint);
page.value =
  location.pathname === "/schedule"
    ? 1
    : location.pathname === "/clips"
      ? 5
      : Math.min(
          7,
          Math.max(
            0,
            Number(new URLSearchParams(location.search).get("page")) || 0,
          ),
        );
async function poll() {
  if (busy.value || document.hidden) return;
  today.value = date();
  try {
    if ((await (await fetch("/api/rev")).json()) !== rev) await refresh();
  } catch {
    toast("本地服务未连接，正在重试");
  }
}
refresh().catch(() => toast("读取失败，正在重试"));
setInterval(poll, 1800);
window.addEventListener("focus", poll);
window.addEventListener("beforeunload", (e) => {
  if (busy.value) e.preventDefault();
});
