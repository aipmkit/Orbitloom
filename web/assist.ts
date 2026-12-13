import {
  type Item,
  areas,
  today,
  shift,
  groups,
  recipients,
  plus30,
  planned,
} from "./model";
export interface Scope {
  rows: Item[];
  label?: string;
  parent?: string;
  day?: string;
  recipient?: string;
  area?: string;
}
export type Context = {
  page: number;
  view: number;
  day: string;
  month: string;
  area: string;
  module: string;
  parent?: Item;
  recipient: string;
  label: string;
};
export type Proposal = Partial<Item> & { title: string; id: string };
export type Suggestion = Record<string, string>;
export function draftFor(a: Suggestion, c: Context): Proposal {
  const title = String(a.title || "").trim();
  if (title.length > 240) throw Error("名称超过 240 个字，请缩短后再试。");
  if (!title) throw Error("需要补充名称。");
  const kind =
    c.page === 5
      ? "clip"
      : c.page === 4
        ? "task"
        : ["req", "project", "clip"].includes(a.kind)
          ? a.kind
          : "task";
  const area =
    kind === "project"
      ? "life"
      : kind === "req"
        ? "work"
        : c.page === 4 || a.area === "shop"
          ? "shop"
          : c.page === 3
            ? "life"
            : c.page === 2
              ? "work"
              : Object.hasOwn(areas, a.area)
                ? a.area
                : c.area;
  const module =
    c.page === 2 && c.view
      ? c.module
      : Object.hasOwn(groups, a.module)
        ? a.module
        : c.module;
  const parent =
    kind === "task" && ((area === "work" && module === "W1") || area === "life")
      ? c.parent?.id
      : "";
  if (
    kind === "task" &&
    area === "work" &&
    module === "W1" &&
    (!parent || c.parent?.phase === "未开始")
  )
    throw Error("先选中一项已开启的需求，再添加阶段任务。也可以直接新建需求。");
  const group = groups[module].findIndex(
    (s) => a.group && (s.includes(a.group) || a.group.includes(s)),
  );
  const date =
    kind === "task" ? a.date || c.day || (a.start ? today.value : "") : "";
  for (const d of [date, a.due?.slice(0, 10)])
    if (d) {
      const dt = new Date(d + "T00:00:00Z");
      if (!Number.isFinite(dt.getTime()) || dt.toISOString().slice(0, 10) !== d)
        throw Error("请检查日期是否有效。");
    }
  if (
    a.due &&
    !/^\d{4}-\d{2}-\d{2}(?:T(?:[01]\d|2[0-3]):[0-5]\d)?$/.test(a.due)
  )
    throw Error("请检查截止时间。");
  const slots =
    a.start && kind === "task"
      ? [
          {
            startTime: a.start,
            endTime:
              a.end === "00:00" && a.start !== "00:00"
                ? "24:00"
                : a.end || plus30(a.start),
          },
        ]
      : [];
  if (
    slots.some(
      (s) =>
        !/^([01]\d|2[0-3]):[0-5]\d$/.test(s.startTime) ||
        !/^(([01]\d|2[0-3]):[0-5]\d|24:00)$/.test(s.endTime) ||
        s.endTime <= s.startTime,
    )
  )
    throw Error("请补充同一天内的有效时段。");
  return {
    id: crypto.randomUUID(),
    title,
    kind,
    area,
    module,
    parent,
    group: group < 0 ? (module === "W2" ? 3 : 0) : group,
    recipient: recipients.includes(a.recipient) ? a.recipient : c.recipient,
    date,
    slots,
    order: parent && area === "life" ? Date.now() : undefined,
    month: c.month,
    number: a.number || "",
    notes: a.notes || "",
    due: kind === "req" ? a.due?.slice(0, 10) || "" : a.due || "",
    phase: "未开始",
    repeat: "",
  };
}
export function summary(x: Proposal) {
  if (x.kind === "clip") return "高频剪贴 · " + x.notes;
  if (x.kind === "req")
    return [
      x.month,
      "新需求",
      x.number,
      x.due ? "PRD 截止 " + x.due : "",
      x.notes,
    ]
      .filter(Boolean)
      .join(" · ");
  if (x.kind === "project") return "生活区 · 新项目";
  return [
    x.area === "work"
      ? x.module + " · " + groups[x.module!][x.group!]
      : x.area === "life"
        ? "生活"
        : "购物 · " + x.recipient,
    planned(x as Item),
    x.due ? "截止 " + x.due.replace("T", " ") : "",
    x.notes,
  ]
    .filter(Boolean)
    .join("　");
}
export function quick(input: string, c: Context) {
  if (c.page !== 5 && input.trim().startsWith("「")) {
    const quoted = input.trim().match(/^「\s*([^\n]+)\s*」$/);
    if (!quoted || quoted[1].includes("」「"))
      throw Error("本地速记一次请粘贴一条「时间 任务」。");
    input = quoted[1].trim().replace(/(\d)\s*[～~–]\s*(?=\d)/g, "$1–");
  }
  let t = input
    .trim()
    .replace(
      /^(请|帮我|麻烦|给我|把|在这里|新建|添加|加个|加上|新增|记下|记录|安排|一条|一个|任务|事项|购物清单|[:：\s])+/,
      "",
    );
  let a: Suggestion = {};
  const isShopping = (title: string) =>
    /^(?:给.{0,8})?(?:买|购买|采购)/.test(title) &&
    !/买家|买方|买点分析|买单率|购买率|购买流程|购买转化|下单流程|下单转化|购买意愿|购买按钮/.test(title);
  if (c.page === 5) {
    const content = t.replace(/^剪贴[:：\s]*/, "");
    const cut = content.search(/[：:](?!\/\/)/);
    return [
      {
        title: cut > 0 ? content.slice(0, cut) : content.slice(0, 16),
        kind: "clip",
        notes: cut > 0 ? content.slice(cut + 1) : content,
      },
    ];
  }
  if (c.page === 3 && /^项目/.test(t))
    return [{ kind: "project", title: t.replace(/^项目[：:\s]*/, "") }];
  t = t.replace(/(今天|明天|后天|\d{4}-\d\d-\d\d)/, (d) => {
    a.date =
      d.length === 2
        ? shift(today.value, ["今天", "明天", "后天"].indexOf(d))
        : d;
    return "";
  });
  t = t
    .replace(/两点/g, "二点")
    .replace(
      /(上午|下午|早上|晚上|中午)?([一二三四五六七八九十]{1,2})点/g,
      (_, part, n) => {
        const i = "零一二三四五六七八九十".indexOf(n);
        return (
          (part || "") +
          (i > 0 ? i : n === "十一" ? 11 : n === "十二" ? 12 : n) +
          "点"
        );
      },
    )
    .replace(
      /(上午|下午|晚上|早上|中午)?\s*(\d{1,2})(?:[:：点]\s*(\d\d|半)?)(?:\s*[-—–~～至到]\s*(\d{1,2})(?:[:：点]\s*(\d\d|半)?)?)?[:：]?/,
      (_, part, h, m, e, n) => {
        const fmt = (h: string, m: string) =>
          String(
            +h + (/下午|晚上|中午/.test(part) && +h < 12 ? 12 : 0),
          ).padStart(2, "0") +
          ":" +
          (m === "半" ? "30" : m || "00");
        a.start = fmt(h, m);
        if (e) a.end = fmt(e, n);
        return "";
      },
    );
  t = t.trim().replace(/^安排\s*/, "");
  if (c.page === 2 && c.view === 1 && !isShopping(t) &&
      (/^需求/.test(t) || (!c.parent && !a.start)))
    return [{ kind: "req", title: t.replace(/^需求[：:\s]*/, "") }];
  if (c.page === 4 || isShopping(t.trim())) {
    a.area = "shop";
    a.recipient =
      recipients.find((k) => t.includes(k)) ||
      (/猫|狗|宠物/.test(t)
        ? "宠物"
        : /伴侣/.test(t)
          ? "对象"
          : /爸|妈/.test(t)
            ? "家人"
            : c.recipient);
    t = t
      .trim()
      .replace(
        /^(?:给?(对象|家人|个人|宠物|猫咪?|狗狗?)?(购买|买|添置)|(?:对象|家人|个人|宠物)(?=[：: ]))[：:\s]*/,
        "",
      );
  } else {
    if (/^生活/.test(t)) a.area = "life";
    t = t.replace(/^(生活|工作)[：:\s]*/, "");
    for (const name of groups[c.module])
      if (t.startsWith(name)) {
        a.group = name;
        t = t.slice(name.length).replace(/^[：:\s]+/, "");
      }
  }
  t = t.replace(/^(?:安排|开个|加个)\s*/, "");
  return t
    .split(a.area === "shop" ? /[、，,和\n]/ : /[；;\n]/)
    .map((s) => ({ ...a, title: s.trim() }))
    .filter((x) => x.title);
}
