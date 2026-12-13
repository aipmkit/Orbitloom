<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";
import {
  type Scope,
  type Context,
  type Proposal,
  type Suggestion,
  draftFor,
  quick,
  summary,
} from "./assist";
import {
  page,
  view,
  today,
  month,
  q,
  daily,
  calendar,
  dayOf,
  shift,
  all,
  reqs,
  projects,
  Icon,
  refresh,
  run,
  toast,
  planned,
  areas,
  busy,
  opened,
  selected,
  project,
  error,
} from "./model";
const props = defineProps<{ visible: boolean; title: string; scope?: Scope }>();
defineEmits(["close"]);
const ctx = computed<Context>(() => ({
  page: page.value,
  view: view.value,
  label: props.scope?.label || props.title,
  day: page.value === 0 ? today.value : props.scope?.day || "",
  month: month.value || today.value.slice(0, 7),
  area: props.scope?.area || "work",
  module: page.value === 2 && view.value ? "W" + view.value : "W2",
  parent: all.value.find((x) => x.id === props.scope?.parent),
  recipient: props.scope?.recipient || "个人",
}));
const name = computed(() =>
  [
    props.title,
    props.scope?.label,
    ctx.value.parent?.title,
    page.value === 1 && ctx.value.day
      ? ctx.value.day.slice(5).replace("-", "/")
      : "",
    page.value === 1 && props.scope?.area ? areas[ctx.value.area] : "",
  ]
    .filter(Boolean)
    .join("  /  "),
);
const hints = computed(() =>
  page.value === 4
    ? "说出要买的东西，我会按购买对象分好。"
    : page.value === 1
      ? "说出时间和事项，我会为你安排日程。"
      : page.value === 5
        ? "可用本地速记保存常用文字，已有正文不会发送给模型。"
        : page.value === 6
          ? "账本由 ezBookkeeping 独立管理。"
          : "我会跟随当前页面整理内容，确认后再写入。",
);
const rows = computed(() => (page.value === 6 ? [] : props.scope?.rows || []));
const pending = computed(() => rows.value.filter((x) => x.status !== "done"));
const demands = computed(() =>
  reqs.value.filter(
    (x) =>
      (!month.value || x.month === month.value) &&
      (!selected.value || selected.value === x.id),
  ),
);
const stats = computed(() =>
  page.value === 2 && view.value === 1
    ? demands.value.length + " 个需求 · " + pending.value.length + " 项待办"
    : page.value === 6
      ? "使用原账本"
      : page.value === 5
        ? rows.value.length + " 条剪贴"
        : page.value === 7
          ? rows.value.length + " 项有更新"
          : pending.value.length +
            " 项待办 · " +
            (rows.value.length - pending.value.length) +
            " 已完成",
);
type Msg = {
  user?: boolean;
  text: string;
  drafts?: Proposal[];
  saved?: boolean;
  origin?: string;
  skip?: boolean;
};
const sessions = ref<Record<string, Msg[]>>({});
const key = computed(() =>
  [
    page.value,
    view.value,
    ctx.value.parent?.id,
    props.scope?.label,
    ctx.value.area,
    ctx.value.day,
    page.value === 2 ? month.value : "",
  ].join("/"),
);
const chat = computed(() => sessions.value[key.value] || []);
const prompt = ref(""),
  asking = ref(false),
  activeKey = ref(""),
  remote = ref(false),
  titles = ref(false),
  feed = ref<HTMLElement>(),
  input = ref<HTMLTextAreaElement>(),
  reloading = ref(false);
const samples = computed(
  () =>
    [
      ["下午三点安排复盘", "今天有哪些待办？"],
      ["明天下午两点开会", "列出当前安排"],
      [
        view.value === 1
          ? ctx.value.parent && ctx.value.parent.phase !== "未开始"
            ? "PRD 阶段：整理评审问题"
            : "新建需求：优化搜索体验"
          : view.value === 3
            ? "AI 自动化：整理提示词"
            : "数据分析：核对数据",
        view.value === 1 && !ctx.value.parent
          ? "本月有哪些需求？"
          : "列出本页待办",
      ],
      [
        ctx.value.parent ? "整理项目资料" : "新建项目：周末旅行",
        "列出本页待办",
      ],
      ["给宠物买猫粮和猫砂", "还有哪些东西没买？"],
      ["剪贴：周报开头：本周进展如下", "这里有多少条剪贴？"],
      ["怎么打开完整账本？", "购物清单会自动记账吗？"],
      ["今天有哪些待办？", "最近更新了哪些任务？"],
    ][page.value],
);
function scroll() {
  nextTick(() => {
    if (feed.value) feed.value.scrollTop = feed.value.scrollHeight;
  });
}
watch(key, () => {
  titles.value = false;
  prompt.value = "";
  scroll();
});
watch(() => props.visible, scroll);
watch([remote, q], () => {
  titles.value = false;
});
function clear() {
  sessions.value[key.value] = [];
  prompt.value = "";
  titles.value = false;
}
async function reload() {
  reloading.value = true;
  try {
    await refresh();
    toast("已同步最新数据");
  } catch {
    toast("刷新失败，请检查本地服务");
  } finally {
    reloading.value = false;
  }
}
function list(xs: typeof rows.value) {
  return xs.length
    ? xs
        .slice(0, 20)
        .map((x, i) =>
          [
            i + 1 + ".",
            x.title,
            planned(x),
            x.status === "done" ? "已完成" : "",
          ]
            .filter(Boolean)
            .join(" "),
        )
        .join("\n") +
        (xs.length > 20 ? "\n共 " + xs.length + " 项，仅列前 20 项" : "")
    : "没有符合条件的事项。";
}
async function send() {
  const text = prompt.value.trim();
  if (!text || asking.value || busy.value) return;
  const c = ctx.value,
    id = key.value;
  sessions.value[id] ??= [];
  const msgs = sessions.value[id];
  const history = msgs
    .filter((m) => !m.skip)
    .slice(-6)
    .map((m) => ({
      role: m.user ? "user" : "assistant",
      text: m.text.slice(0, 650),
      drafts: m.saved
        ? []
        : m.drafts?.map((x) => (summary(x) + " " + x.title).slice(0, 320)),
    }));
  const push = (m: Msg) => {
    msgs.push(m);
    scroll();
  };
  const local = (msg: string) =>
    push({ text: msg, origin: "本地", skip: true });
  prompt.value = "";
  activeKey.value = id;
  asking.value = true;
  const user: Msg = { user: true, text, skip: true };
  push(user);
  try {
    if (/^(算了|取消|取消添加|取消草稿|先不加了|不要了)[。！!]*$/.test(text)) {
      for (const m of msgs)
        if (m.drafts && !m.saved) {
          m.drafts = [];
          m.skip = true;
        }
      return local("已取消待确认的草稿，没有改动已保存的数据。");
    }
    if (c.page === 6)
      return local(
        /购物/.test(text)
          ? "仅配置账本适配器后才会自动记支出，在设置的购物记账中查看入账结果。"
          : "资金管理沿用 ezBookkeeping 原版。请在左侧账本内操作，或点击右上角「独立打开账本」。这里不会读取账本或自动记账。",
      );
    if (
      /^(今天有哪些待办|今天有什么事儿?|今天要做什么|今日待办)[？?。]*$/.test(
        text,
      )
    )
      return local(list(daily.value.filter((x) => x.status !== "done")));
    if (
      /^(列出本页待办|(?:还有|有)?哪些东西没买|查看待买|本页有哪些待办|购物清单里有什么|还要买什么)[？?。]*$/.test(
        text,
      )
    )
      return local(
        list(
          /没买|待买|购物清单|还要买/.test(text)
            ? all.value.filter(
                (x) =>
                  x.kind === "task" && x.area === "shop" && x.status !== "done",
              )
            : pending.value,
        ),
      );
    if (
      /^(?:今天|购物|购物清单)?(?:购物)?(?:花了多少(?:钱)?|实付合计|购买合计)[？?。]*$/.test(
        text,
      )
    ) {
      const bought = all.value.filter(
        (x) =>
          x.kind === "task" &&
          x.area === "shop" &&
          x.status === "done" &&
          (!text.startsWith("今天") || x.done?.startsWith(today.value)),
      );
      return local(
        "已购 " +
          bought.length +
          " 项，实付合计 ¥" +
          (bought.reduce((a, x) => a + (x.cents || 0), 0) / 100).toFixed(2),
      );
    }
    if (
      /^(?:今天|明天|本页|查看)?(?:日程|安排|时间)?(?:有冲突吗|冲突|有哪些冲突|有没有冲突)[?？。]*$/.test(
        text,
      )
    ) {
      const list = text.startsWith("本页")
        ? rows.value
        : calendar.value.filter(
            (x) =>
              x.date === shift(today.value, text.startsWith("明天") ? 1 : 0),
          );
      const times = list.flatMap((x) =>
        (x.slots || []).map((s) => ({ name: x.title, date: x.date, ...s })),
      );
      const pairs = times.flatMap((a, i) =>
        times
          .slice(i + 1)
          .filter(
            (b) =>
              b.date === a.date &&
              b.startTime < a.endTime &&
              a.startTime < b.endTime,
          )
          .map(
            (b) =>
              a.date +
              " " +
              [a.startTime, b.startTime].sort()[1] +
              "–" +
              [a.endTime, b.endTime].sort()[0] +
              " " +
              a.name +
              " / " +
              b.name,
          ),
      );
      return local(
        pairs.length ? pairs.slice(0, 20).join("\n") : "没有发现时段重叠。",
      );
    }
    if (/^(本周|这周)(有什么事儿?|有哪些安排|安排了什么)[？?。]*$/.test(text)) {
      const start = shift(today.value, -((new Date().getDay() + 6) % 7));
      return local(
        list(
          calendar.value
            .filter((x) => dayOf(x) >= start && dayOf(x) < shift(start, 7))
            .sort((a, b) => planned(a).localeCompare(planned(b))),
        ),
      );
    }
    if (
      /^(当前页面|这个页面|本页|这里)(有什么|有什么内容|有哪些任务)[？?。]*$/.test(
        text,
      )
    )
      return local(name.value + " · " + stats.value + "\n" + list(rows.value));
    if (
      /^(本月|这个月|这里|当前|现在页面)?(有哪些需求|有什么需求|需求列表)[?？。]*$/.test(
        text,
      )
    ) {
      return local(
        demands.value
          .map(
            (x) =>
              x.title + " · " + x.phase + (x.due ? " · PRD 截止 " + x.due : ""),
          )
          .join("\n") || "当前月份没有需求。",
      );
    }
    if (/^(生活区)?(有哪些项目|有什么项目|项目列表)[?？。]*$/.test(text))
      return local(list(projects.value));
    if (text === "这里有多少条剪贴？") return local(stats.value);
    if (text === "最近更新了哪些任务？" || text === "列出当前安排")
      return local(list(rows.value));
    let drafts: Suggestion[] = [],
      answer = "",
      origin = "本地";
    const simple =
      /^(?:给(?:个人|对象|家人|宠物))?买[\u4e00-\u9fa5、，]{1,24}$/.test(
        text,
      ) &&
      !/(今天|明天|后天|下周|月底|周[一二三四五六日]|元|块|吗|要不要|还是|推荐|什么|预算|多少钱|另外|再给|然后|[和、，]给|几点|一共)/.test(
        text,
      );
    if (!remote.value || (simple && c.page !== 5)) {
      if (simple && remote.value) msgs[msgs.length - 1].skip = false;
      if (/[?？]$/.test(text))
        return local(
          "本地速记用于添加数据。需要讨论或调整草稿，请切换到智能对话。",
        );
      drafts = quick(text, c);
    } else {
      origin = "Codex";
      msgs[msgs.length - 1].skip = false;
      const body = {
        input: text,
        today: today.value,
        weekday: new Date().toLocaleDateString("zh-CN", { weekday: "long" }),
        page: props.title,
        view: c.label,
        defaultDate: c.day,
        defaultArea: c.area,
        month: c.month,
        selectedParent: !!c.parent,
        parentPhase: c.parent?.phase,
        defaultRecipient: c.recipient,
        stats: stats.value,
        history,
        rows:
          titles.value && c.page !== 5
            ? rows.value
                .slice(0, 30)
                .map((x) => [x.title.slice(0, 90), x.status, planned(x)])
            : undefined,
      };
      const r = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Zhixu-Chat": "1" },
        body: JSON.stringify(body),
        signal: AbortSignal.timeout(70000),
      });
      const reply = await r.json();
      if (!r.ok) throw Error(reply.error);
      answer = reply.answer;
      drafts = reply.drafts;
    }
    if (drafts.length > 10) throw Error("一次最多添加 10 条，请拆分后再试。");
    const items = drafts.map((a) => draftFor(a, c));
    if (items.length) {
      for (const m of msgs) if (m.drafts && !m.saved) m.drafts = [];
      push({
        text: answer || "确认一下这些内容，再加入页面。",
        drafts: items,
        origin,
        skip: !remote.value,
      });
    } else
      push({
        skip: !remote.value,
        text: answer || "请告诉我想添加的内容。",
        origin,
      });
  } catch (e) {
    local(e instanceof Error ? e.message : "连接失败，请重试。");
    if (id === key.value && !prompt.value) prompt.value = text;
  } finally {
    asking.value = false;
    scroll();
  }
}
async function commit(m: Msg) {
  if (busy.value || asking.value || m.saved || !m.drafts?.length) return;
  activeKey.value = key.value;
  asking.value = true;
  try {
    for (const x of [...m.drafts]) {
      const exists = all.value.find(
        (v) =>
          v.id === x.id ||
          (v.kind === x.kind &&
            v.title === x.title &&
            v.status !== "done" &&
            (x.kind === "req"
              ? v.month === x.month && v.number === x.number
              : x.kind === "clip"
                ? v.notes === x.notes
                : x.kind === "project"
                  ? true
                  : v.area === x.area &&
                    (x.area === "shop"
                      ? x.recipient === v.recipient
                      : (x.area !== "work" ||
                          (v.module === x.module && v.group === x.group)) &&
                        (v.parent || "") === (x.parent || "") &&
                        (v.date || "") === (x.date || "") &&
                        planned(v) === planned(x as typeof v)))),
      );
      if (
        !exists &&
        x.parent &&
        x.area === "work" &&
        all.value.find((p) => p.id === x.parent)?.phase === "未开始"
      ) {
        m.text = "该需求还未开启，请先选择需求状态。";
        return;
      }
      if (!exists && !(await run("create", x, undefined, "秩序 AI"))) {
        m.text = error.value || "保存失败，重试不会重复添加";
        return;
      }
      if (exists && exists.id !== x.id) {
        m.text = "同名内容已存在，已跳过。";
        continue;
      }
      if (x.parent && x.area === "work") opened.value.push(x.parent);
      if (x.parent && x.area === "life") project.value = x.parent;
      if (x.kind === "project") project.value = x.id;
      if (x.kind === "req") selected.value = "";
      if (
        page.value === 2 &&
        x.area === "work" &&
        x.kind === "task" &&
        x.module !== "W1"
      )
        month.value = (x.date || x.due || today.value).slice(0, 7);
      if (x.kind === "task" && x.area === "life" && !x.parent)
        project.value = "independent";
    }
    q.value = "";
    m.saved = true;
    m.text = m.drafts.every((x) => all.value.some((v) => v.id === x.id))
      ? "已保存，相关页面已同步。"
      : "已同步，跳过了重复内容。";
  } finally {
    asking.value = false;
    scroll();
  }
}
function enter(e: KeyboardEvent) {
  if (e.isComposing || e.shiftKey) return;
  e.preventDefault();
  send();
}
</script>
<template>
  <section v-show="visible" class="aiRail" aria-label="秩序 AI 助手">
    <div class="aiHead">
      <span class="spark">✦</span><b>秩序 AI</b><span class="grow" />
      <button title="刷新页面数据" @click="reload" :disabled="reloading">
        <Icon i="rotate-ccw" /></button
      ><button title="新对话" :disabled="asking" @click="clear">
        <Icon i="plus" /></button
      ><button title="收起助手" @click="$emit('close')">
        <Icon i="chevron-right" />
      </button>
    </div>
    <div class="scope">
      <span class="liveDot"></span><strong :title="name">{{ name }}</strong
      ><small>{{ stats }}</small>
    </div>
    <div class="aiFeed" ref="feed" aria-live="polite">
      <div v-if="!chat.length" class="hello">
        <svg viewBox="0 0 292 110" aria-hidden="true">
          <g fill="none" stroke="currentColor" stroke-width=".9">
            <path
              v-for="i in 19"
              :opacity="0.14 + i * 0.024"
              :d="
                'M -8 ' +
                (68 - i * 1.7) +
                ' C 60 ' +
                (124 - i * 4) +
                ' 98 ' +
                (-51 + i * 5) +
                ' 168 ' +
                (52 + i * 1.7) +
                ' S 251 ' +
                (-10 + i * 4) +
                ' 310 ' +
                (39 + i * 2)
              "
            />
          </g>
          <path
            d="M195 6 Q196 18 207 19 Q196 20 195 32 Q194 20 183 19 Q194 18 195 6 M211 3 Q211 9 217 9 Q211 10 211 16 Q211 10 205 9 Q211 9 211 3"
            fill="currentColor"
          />
        </svg>
        <h2>
          {{
            page === 4
              ? "想添点什么？"
              : page === 6
                ? "打开你的账本"
                : page === 5
                  ? "留下一段常用内容"
                  : page === 0
                    ? "今天怎么安排？"
                    : "接下来，做点什么？"
          }}
        </h2>
        <p>{{ hints }}</p>
        <button
          v-for="sample in samples"
          @click="
            prompt = sample;
            input?.focus();
          "
        >
          {{ sample }} <span>↗</span>
        </button>
      </div>
      <template v-for="(m, i) in chat" :key="i">
        <div v-if="m.user" class="userMsg">{{ m.text }}</div>
        <div v-else class="answer">
          <small>✦　{{ m.origin }}</small>
          <div>{{ m.text }}</div>
          <div v-if="m.drafts?.length" class="proposals">
            <div v-for="(x, j) in m.drafts" class="proposal">
              <button
                v-if="!m.saved"
                title="移除此条"
                @click="m.drafts.splice(j, 1)"
                :disabled="asking"
              >
                ×
              </button>
              <b>{{ x.title }}</b
              ><small>{{ summary(x) }}</small>
            </div>
            <button
              v-if="!m.saved"
              class="primary"
              @click="commit(m)"
              :disabled="busy || asking"
            >
              确认添加 · {{ m.drafts.length }} 项
            </button>
          </div>
        </div>
      </template>
      <div class="thinking" v-if="asking">
        ✦　{{
          key !== activeKey
            ? "正在处理另一个页面的请求"
            : busy
              ? "正在保存"
              : "正在处理"
        }}…
      </div>
    </div>
    <div class="compose">
      <label
        v-if="remote && page !== 6 && page !== 5 && rows.length"
        class="aiPermit"
        ><input type="checkbox" v-model="titles" /> 附带标题、状态和时间（最多
        30 条）</label
      >
      <div class="aiInput">
        <textarea
          aria-label="输入消息"
          ref="input"
          v-model="prompt"
          maxlength="2000"
          @keydown.enter="enter"
          rows="3"
          :placeholder="remote ? '说说你的想法…' : '直接输入要添加的内容…'"
        />
        <div class="row">
          <select v-model="remote" :disabled="asking" aria-label="对话方式">
            <option :value="true">智能对话</option>
            <option :value="false">本地速记</option></select
          ><span class="grow" /><button
            class="sendAI"
            aria-label="发送"
            title="发送"
            @click="send"
            :disabled="!prompt.trim() || asking || busy"
          >
            ↑
          </button>
        </div>
      </div>
      <small
        >{{
          page === 6
            ? "账本内容不发送给 AI"
            : remote
              ? "对话与页面摘要发送给 Codex"
              : "本机处理 · 不调用模型"
        }}　⇧ Enter 换行</small
      >
    </div>
  </section>
</template>
