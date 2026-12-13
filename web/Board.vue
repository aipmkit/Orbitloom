<script setup lang="ts">
import { computed, ref } from "vue";
import {
  Item,
  recipients,
  money,
  busy,
  groups,
  Icon,
  tasks,
  calendar,
  daily,
  today,
  areas,
  reqs,
  projects,
  project,
  month,
  selected,
  opened,
  phases,
  all,
  page,
  view,
  matches,
  pending,
  open,
  edit,
  run,
  tone,
  dragging,
  dayOf,
  toast,
  q,
  actual,
} from "./model";
import Horizon from "./Horizon.vue";
import { options } from "./preferences";
import Card from "./Card.vue";
const quick = ref("");
const work = computed(() =>
  tasks.value.filter((x) => x.area === "work" && matches(x)),
);
const local = computed(() =>
  tasks.value.filter((x) => x.area === "life" && matches(x)),
);
const recipient = ref("个人"),
  copied = ref("");
const current = computed(() =>
  project.value === "independent"
    ? undefined
    : projects.value.find((x) => x.id === project.value) || projects.value[0],
);
const requests = computed(() =>
  reqs.value
    .filter(
      (x) =>
        (!month.value || x.month === month.value) &&
        (!selected.value || selected.value === x.id) &&
        (matches(x) || work.value.some((y) => y.parent === x.id)),
    )
    .sort(
      (a, b) => Number(a.phase === "已上线") - Number(b.phase === "已上线"),
    ),
);
const children = (r: Item) => tasks.value.filter((x) => x.parent === r.id);
const clips = computed(() =>
  all.value
    .filter((x) => x.kind === "clip" && matches(x))
    .sort((a, b) => Number(!!b.pinned) - Number(!!a.pinned)),
);
const completed = (items: Item[]) =>
  items
    .filter((x) => x.status === "done")
    .sort((a, b) => (b.done || "").localeCompare(a.done || ""));
const progress = ["待办", "进行", "完成", "长期"];
const panes = computed(() => {
  if (page.value === 0)
    return [{ titles: Object.values(areas), list: daily.value, id: "daily" }];
  if (page.value === 4)
    return [
      {
        titles: recipients,
        list: tasks.value.filter((x) => x.area === "shop" && matches(x)),
        id: "shop",
      },
    ];
  if (view.value === 0)
    return [
      {
        titles: progress,
        list: page.value === 3 ? local.value : work.value,
        id: "progress",
      },
    ];
  if (page.value === 3) {
    const solo = {
      titles: ["独立事项"],
      list: local.value.filter((x) => !x.parent),
      id: "independent",
    };
    if (!current.value) return [solo];
    return [
      {
        titles: ["事情清单"],
        list: local.value
          .filter((x) => x.parent === current.value?.id)
          .sort((a, b) => (b.order || 0) - (a.order || 0)),
        id: "project",
      },
      ...(solo.list.length ? [solo] : []),
    ];
  }
  if (view.value === 1)
    return requests.value.map((x) => ({
      titles: groups.W1,
      list: children(x),
      id: x.id,
    }));
  return [
    {
      titles: groups["W" + view.value],
      list: work.value.filter(
        (x) =>
          x.module === "W" + view.value &&
          (!month.value ||
            (dayOf(x) || x.created || "").startsWith(month.value)),
      ),
      id: "W" + view.value,
    },
  ];
});
function cols(xs: Item[], id: string, i: number) {
  if (id === "progress")
    return xs.filter(
      (x) =>
        (x.status === "done"
          ? 2
          : x.status === "doing"
            ? 1
            : x.repeat
              ? 3
              : 0) === i,
    );
  if (id === "daily") return xs.filter((x) => x.area === Object.keys(areas)[i]);
  if (id === "shop")
    return xs.filter((x) => (x.recipient || "个人") === recipients[i]);
  if (id === "project" || id === "independent") return xs;
  return xs.filter((x) => x.group === i);
}
function create(id: string, i: number) {
  if (id === "daily") return open({ area: Object.keys(areas)[i] });
  if (id === "progress")
    return open(i === 3 ? { repeat: "每周", date: today.value } : {});
  if (id === "shop") return open({ recipient: recipients[i] });
  if (id === "independent") return open();
  if (id === "project")
    return open({ parent: current.value?.id, order: Date.now() });
  if (["W2", "W3"].includes(id)) return open({ module: id, group: i });
  open({ module: "W1", parent: id, group: i });
}
const req = (id: string) => requests.value.find((x) => x.id === id);
function fold(x: Item) {
  if (x.phase === "未开始") return toast("选择需求状态后开启四个阶段");
  opened.value = opened.value.includes(x.id)
    ? opened.value.filter((id) => id !== x.id)
    : [x.id, ...opened.value];
}
async function phase(x: Item, e: Event) {
  const phase = (e.target as HTMLSelectElement).value;
  if (await edit(x, { phase })) {
    opened.value = opened.value.filter((id) => id !== x.id);
    if (phase !== "未开始") opened.value.push(x.id);
  } else (e.target as HTMLSelectElement).value = x.phase;
}
async function drop(id: string, i: number) {
  const x = dragging.value;
  if (!x) return;
  if (id === "shop") return edit(x, { recipient: recipients[i] });
  if (id === "progress") {
    if (i === 3)
      return open({ ...x, repeat: "每周", date: x.date || today.value });
    return run(["reset", "start", "complete"][i], x);
  }
  if (id === "daily") {
    const area = Object.keys(areas)[i];
    if (x.area === "shop" && area !== "shop")
      return toast("购物事项保留在购物清单");
    if (area !== x.area)
      return edit(x, { area, parent: "", module: "W2", group: 3 });
    return;
  }
  if (req(id) || id === "W2" || id === "W3")
    return edit(x, { group: i, parent: req(id) ? id : "" });
}
async function quickAdd() {
  const title = quick.value.trim();
  if (!title) return;
  if (
    page.value === 4 &&
    tasks.value.some(
      (x) =>
        x.area === "shop" &&
        x.status !== "done" &&
        x.title === title &&
        (x.recipient || "个人") === recipient.value,
    )
  )
    return toast("已在待买清单中");
  if (
    await run("create", {
      id: crypto.randomUUID(),
      kind: "task",
      title,
      recipient: page.value === 4 ? recipient.value : undefined,
      area: page.value === 4 ? "shop" : "life",
      parent: page.value === 4 ? "" : current.value?.id,
      slots: [],
      order: Date.now(),
    })
  ) {
    quick.value = "";
    q.value = "";
  }
}
async function copy(x: Item) {
  try {
    await navigator.clipboard.writeText(x.notes);
    copied.value = x.id;
    setTimeout(() => {
      if (copied.value === x.id) copied.value = "";
    }, 1500);
    toast("已复制");
  } catch {
    toast("无法复制，请检查剪贴板权限");
  }
}
defineExpose({
  scope: computed(() => ({
    rows: page.value === 5 ? clips.value : panes.value.flatMap((p) => p.list),
    parent:
      page.value === 3 && view.value === 1
        ? current.value?.id
        : page.value === 2 && view.value === 1
          ? selected.value ||
            (requests.value.filter((r) => opened.value.includes(r.id))
              .length === 1
              ? requests.value.find((r) => opened.value.includes(r.id))?.id
              : "")
          : "",
    label:
      page.value === 2
        ? ["工作进度", "W1 需求", "W2 业务", "W3 提效"][view.value]
        : page.value === 3
          ? view.value
            ? "个人项目"
            : "生活进度"
          : "",
    recipient: recipient.value,
  })),
});
</script>
<template>
  <div v-if="page === 5" class="clips">
    <article
      class="box"
      :class="{ pinned: x.pinned }"
      v-for="x in clips"
      :key="x.id"
    >
      <div class="row">
        <strong class="grow">{{ x.title }}</strong
        ><button @click="edit(x, { pinned: !x.pinned })">
          {{ x.pinned ? "取消置顶" : "置顶" }}</button
        ><button @click="open(x)">编辑</button
        ><button class="btn" @click="copy(x)">
          {{ copied === x.id ? "已复制" : "复制" }}
        </button>
      </div>
      <small v-if="x.subcategory">{{ x.subcategory }}</small>
      <pre @click="copy(x)" title="点击复制全文">{{ x.notes }}</pre>
    </article>
    <div v-if="!clips.length" class="blank">暂无剪贴内容</div>
  </div>
  <template v-else>
    <Horizon v-if="page === 0 && options.landscape" />
    <div v-else-if="page === 0" class="row intro">
      <span class="grow">{{
        new Date(today + "T12:00").toLocaleDateString("zh-CN", {
          dateStyle: "full",
        })
      }}</span
      ><small>已完成 {{ completed(daily).length }} / {{ daily.length }}</small
      ><progress :value="completed(daily).length" :max="daily.length || 1" />
    </div>
    <div v-if="page === 2 && view === 1" class="row summary">
      <small class="grow">{{ requests.length }} 个需求</small
      ><button @click="opened = requests.map((x) => x.id)">展开全部</button
      ><button @click="opened = []">收起全部</button>
    </div>
    <div v-if="page === 3 && view" class="row intro projects">
      <button
        :class="!current ? 'primary' : 'btn'"
        @click="project = 'independent'"
      >
        独立事项</button
      ><button
        v-for="x in projects"
        :class="current === x ? 'primary' : 'btn'"
        @click="project = x.id"
      >
        {{ x.title }}　{{ completed(children(x)).length }} /
        {{ children(x).length }}</button
      ><button v-if="current" @click="open(current)">编辑项目</button>
    </div>
    <form
      v-if="page === 4 || (page === 3 && view && current)"
      id="buy"
      class="row box"
      @submit.prevent="quickAdd"
    >
      <select aria-label="购买对象" v-if="page === 4" v-model="recipient">
        <option v-for="n in recipients">{{ n }}</option>
      </select>
      <input
        class="grow"
        v-model="quick"
        required
        maxlength="240"
        :placeholder="page === 4 ? '想买什么？' : '写下下一件事，按回车添加'"
      /><button class="primary" :disabled="busy">＋ 添加</button>
    </form>
    <div v-if="!panes.length" class="blank">
      <Icon :i="page === 3 ? 'house' : 'notebook-text'" />
      <p>
        {{
          q
            ? "没有匹配的结果"
            : page === 3
              ? "从一个生活项目开始"
              : "本月还没有需求"
        }}
      </p>
      <button
        class="btn"
        @click="open({ kind: page === 3 ? 'project' : 'req' })"
      >
        ＋ 新建{{ page === 3 ? "项目" : "需求" }}
      </button>
    </div>
    <div
      v-for="p in panes"
      :key="p.id"
      :class="{ req: req(p.id), expanded: opened.includes(p.id) }"
    >
      <div
        v-if="req(p.id)"
        v-for="r in [req(p.id)!]"
        class="row rhead"
        @click="fold(r)"
      >
        <span class="chev"><Icon i="chevron-right" /></span
        ><small v-if="r.number" class="code">{{ r.number }}</small
        ><strong class="grow">{{ r.title }}</strong
        ><small v-if="r.due">PRD 截止 {{ r.due }}</small>
        <progress
          v-if="p.list.length"
          :value="completed(p.list).length"
          :max="p.list.length"
        /><small>{{ completed(p.list).length }} / {{ p.list.length }}</small>
        <select
          class="phase"
          :value="r.phase"
          @click.stop
          @change="phase(r, $event)"
        >
          <option v-for="s in phases">{{ s }}</option>
        </select>
        <button
          v-if="r.phase !== '未开始'"
          class="btn"
          @click.stop="create(r.id, 0)"
        >
          ＋ 任务</button
        ><button @click.stop="open(r)"><Icon i="ellipsis" /></button>
      </div>
      <template
        v-if="
          !req(p.id) || (req(p.id)?.phase !== '未开始' && opened.includes(p.id))
        "
      >
        <div class="row shoppingTotal" v-if="p.id === 'shop'">
          <h3>待买　{{ pending(p.list).length }}</h3>
          <small>已完成 {{ completed(p.list).length }}</small
          ><span class="grow" /><span
            >实付合计
            <b>{{
              money(completed(p.list).reduce((a, x) => a + (x.cents || 0), 0))
            }}</b></span
          >
        </div>
        <div
          class="lanes"
          :class="{ purchases: p.id === 'shop' }"
          :style="{ '--cols': p.titles.length }"
        >
          <section
            class="bucket"
            v-for="(t, i) in p.titles"
            :key="t"
            :style="
              tone(
                (p.id === 'daily'
                  ? [1, 0, 3]
                  : p.id === 'progress'
                    ? [1, 0, 3, 2]
                    : [0, 1, 2, 3])[i],
              )
            "
            @dragover.prevent
            @drop.prevent="drop(p.id, i)"
          >
            <div class="row cap">
              <Icon
                :i="
                  p.id === 'shop'
                    ? ['user-round', 'house', 'house', 'shopping-basket'][i]
                    : p.id === 'daily'
                      ? ['briefcase-business', 'house', 'shopping-basket'][i]
                      : ['notebook-text', 'pencil', 'clock', 'circle-check'][i]
                "
              /><span class="grow">{{ t }}</span
              ><b class="count"
                ><template
                  v-if="
                    p.id !== 'progress' &&
                    completed(cols(p.list, p.id, i)).length
                  "
                  >{{ completed(cols(p.list, p.id, i)).length }} / </template
                >{{ cols(p.list, p.id, i).length }}</b
              >
            </div>
            <button
              v-if="p.id !== 'progress' || i === 0 || i === 3"
              class="ghost"
              @click="create(p.id, i)"
            >
              ＋ 新建{{ p.id === "progress" && i === 3 ? "定时任务" : "" }}
            </button>
            <div
              v-for="(x, j) in cols(p.list, p.id, i)"
              :key="x.id"
              class="row entry"
            >
              <Card :x="x" /><template v-if="p.id === 'project'"
                ><button
                  v-if="j"
                  title="移至顶部"
                  @click="edit(x, { order: Date.now() })"
                >
                  ↑</button
                ><button
                  title="移至末尾"
                  @click="edit(x, { order: -Date.now() })"
                >
                  ↓
                </button></template
              >
            </div>
          </section>
        </div>
      </template>
    </div></template
  >
</template>
