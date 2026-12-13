<script setup lang="ts">
import {
  ref,
  computed,
  onMounted,
  onBeforeUnmount,
  nextTick,
  watch,
} from "vue";
import {
  Item,
  toast,
  Slot,
  Icon,
  calendar,
  today,
  shift,
  date,
  refresh,
  toggle,
  open,
  edit,
  planned,
  matches,
  areas,
  pending,
  tasks,
  dragging,
  run,
  actual,
  dayOf,
} from "./model";
import Card from "./Card.vue";
import { syncing, syncNow as syncDiary, last, fetchInfo } from "./preferences";
const syncInfo = computed(() =>
  last.value.time
    ? "上次同步 " +
      last.value.time +
      (last.value.issues?.length ? " · " + last.value.issues.join("，") : "")
    : "同步日记",
);
onMounted(fetchInfo);
const updateStamp = window.setInterval(fetchInfo, 30000);
onBeforeUnmount(() => clearInterval(updateStamp));
const mode = ref(1),
  focus = ref(today.value),
  scroller = ref<HTMLElement>(),
  slotIndex = ref(-1);
const dates = computed(() => {
  const base = mode.value === 2 ? focus.value.slice(0, 7) + "-01" : focus.value;
  const offset = (new Date(base + "T12:00").getDay() + 6) % 7;
  return Array.from({ length: [1, 7, 42, 1, 1][mode.value] }, (_, i) =>
    shift(base, mode.value === 0 ? 0 : i - offset),
  );
});
function move(dir: number) {
  if (mode.value === 2) {
    const d = new Date(focus.value.slice(0, 7) + "-01T12:00");
    d.setMonth(d.getMonth() + dir);
    focus.value = date(d);
  } else focus.value = shift(focus.value, dir * (mode.value === 0 ? 1 : 7));
}
const area = ref(""),
  hideDone = ref(false),
  pool = ref(false),
  scale = ref(1.85),
  zoom = ref("标准"),
  now = ref(new Date()),
  allDay = ref(true);
const tick = window.setInterval(() => {
  now.value = new Date();
}, 5000);
const minutes = computed(
  () => now.value.getHours() * 60 + now.value.getMinutes(),
);
const list = computed(() =>
  calendar.value.filter(
    (x) =>
      matches(x) &&
      (!area.value || x.area === area.value) &&
      (!hideDone.value || x.status !== "done"),
  ),
);
const waiting = computed(() => pending(list.value).filter((x) => !dayOf(x)));
const shade = (n: number) =>
  n < 60 ? n + "m" : Math.floor(n / 60) + "h" + (n % 60 ? (n % 60) + "m" : "");
const ranges: Record<string, number[]> = {
  适配工作日: [540, 1110],
  全天: [0, 1440],
  上午: [540, 750],
  下午: [840, 1110],
};
const resize = ref<{ id: string; i: number; end: number }>();
const barTop = computed(() => minutes.value * scale.value + "px");
let cleanup = () => {};
function stretch(e: PointerEvent, x: Item, i: number) {
  const rect = (e.currentTarget as HTMLElement)
    .closest(".track")!
    .getBoundingClientRect();
  const min = mins(x.slots[i].startTime) + 1;
  function update(ev: PointerEvent) {
    resize.value = {
      id: x.id,
      i,
      end: Math.max(
        min,
        Math.min(
          1440,
          Math.round((ev.clientY - rect.top) / scale.value / 5) * 5,
        ),
      ),
    };
  }
  function cancel() {
    resize.value = undefined;
    window.removeEventListener("pointermove", update);
    window.removeEventListener("pointerup", finish);
    window.removeEventListener("pointercancel", cancel);
  }
  function finish() {
    if (resize.value) {
      const end = fmt(resize.value.end);
      edit(x, {
        slots: x.slots.map((s, j) => (j === i ? { ...s, endTime: end } : s)),
      });
    }
    cancel();
  }
  cleanup = cancel;
  window.addEventListener("pointermove", update);
  window.addEventListener("pointerup", finish);
  window.addEventListener("pointercancel", cancel);
}
onBeforeUnmount(() => {
  clearInterval(tick);
  cleanup();
});
function unschedule() {
  const x = dragging.value;
  if (!x) return;
  if (x.repeat || x.status !== "todo") return toast("仅支持未开始的非重复任务");
  if (x.due && !confirm("同时移除完成期限并退回待定？")) return;
  edit(x, { date: "", slots: [], due: "" });
  dragging.value = undefined;
}
function fit(value: string) {
  const sc = scroller.value;
  if (!sc) return;
  zoom.value = value;
  const range = ranges[value];
  const center = (sc.scrollTop + sc.clientHeight / 2) / scale.value;
  scale.value = range
    ? Math.min(4, Math.max(0.32, (sc.clientHeight - 8) / (range[1] - range[0])))
    : value === "标准"
      ? 1.85
      : Math.max(0.4, Math.min(4, scale.value * (value === "+" ? 1.25 : 0.8)));
  nextTick(() => {
    sc.scrollTop = range
      ? range[0] * scale.value - 4
      : center * scale.value - sc.clientHeight / 2;
  });
}
function locate() {
  focus.value = today.value;
  nextTick(() => {
    const sc = scroller.value;
    if (sc) sc.scrollTop = minutes.value * scale.value - sc.clientHeight * 0.42;
  });
}
function copySlot(x: Item, date: string, slots: Slot[]) {
  const {
    area,
    title,
    notes,
    group,
    module,
    parent,
    recipient,
    subcategory,
    priority,
    goal,
  } = x;
  open({
    area,
    title,
    notes,
    group,
    module,
    parent,
    recipient,
    subcategory,
    priority,
    goal,
    date,
    slots,
  });
}
const items = (d: string) => list.value.filter((x) => dayOf(x) === d);
const mins = (s: string) => Number(s.slice(0, 2)) * 60 + Number(s.slice(3));
const fmt = (n: number) =>
  String(Math.floor(n / 60)).padStart(2, "0") +
  ":" +
  String(n % 60).padStart(2, "0");
function blocks(d: string) {
  const a = items(d)
    .flatMap((x) =>
      x.slots.map((s, i) => ({
        x,
        i,
        start: mins(s.startTime),
        end:
          resize.value?.id === x.id && resize.value.i === i
            ? resize.value.end
            : mins(s.endTime),
        col: 0,
        width: 1,
      })),
    )
    .sort((a, b) => a.start - b.start);
  let first = 0,
    until = -1,
    width = 0;
  for (const [i, v] of a.entries()) {
    if (v.start >= until) {
      first = i;
      width = 0;
    }
    const active = a.slice(first, i).filter((w) => w.end > v.start);
    while (active.some((w) => w.col === v.col)) v.col++;
    until = Math.max(until, v.end);
    width = Math.max(width, v.col + 1);
    for (let j = first; j <= i; j++) a[j].width = width;
  }
  return a;
}
function create(d: string, h?: number) {
  open({
    area: area.value || "work",
    date: d,
    slots:
      h === undefined
        ? []
        : [{ startTime: fmt(h), endTime: fmt(Math.min(h + 30, 1440)) }],
  });
}
function minute(e: MouseEvent) {
  return Math.min(
    1425,
    Math.max(
      0,
      Math.floor(
        (e.clientY -
          (e.currentTarget as HTMLElement).getBoundingClientRect().top) /
          (scale.value * 15),
      ) * 15,
    ),
  );
}
function drop(d: string, m?: number, copy = false) {
  let x = dragging.value;
  if (!x) return;
  let slots = x.slots.map((s) => ({ ...s }));
  if (m !== undefined) {
    let i = Math.max(slotIndex.value, 0),
      s = slots[i],
      duration = s ? mins(s.endTime) - mins(s.startTime) : 30;
    slots[i] = {
      ...s,
      startTime: fmt(m),
      endTime: fmt(Math.min(1440, m + duration)),
    };
  } else if (mode.value <= 1) slots = [];
  if (copy) copySlot(x, d, slots);
  else edit(x, { date: d, slots });
  dragging.value = undefined;
  slotIndex.value = -1;
}
function reset() {
  nextTick(() => {
    const sc = scroller.value;
    if (!sc) return;
    if (ranges[zoom.value]) fit(zoom.value);
    else
      sc.scrollTop =
        scale.value *
          (dates.value.includes(today.value) ? minutes.value : 540) -
        sc.clientHeight * 0.36;
  });
}
onMounted(reset);
watch(mode, reset);
defineExpose({
  scope: computed(() => ({
    rows:
      mode.value === 4
        ? waiting.value
        : mode.value === 3
          ? list.value
          : list.value.filter((x) => dates.value.includes(dayOf(x))),
    label: ["每日", "本周", "本月", "全部任务", "待定任务"][mode.value],
    day: mode.value < 3 ? focus.value : "",
    area: area.value,
  })),
});
</script>
<template>
  <div class="row intro calbar">
    <div class="seg">
      <button
        v-for="(n, i) in ['每日', '本周', '本月', '全部任务', '待定任务']"
        :class="{ on: i === mode }"
        @click="mode = i"
      >
        {{ n }}
      </button>
    </div>
    <template v-if="mode < 3"
      ><button @click="move(-1)"><Icon i="chevron-left" /></button
      ><input
        type="date"
        :value="focus"
        @change="focus = ($event.target as HTMLInputElement).value || today"
      /><button @click="move(1)"><Icon i="chevron-right" /></button
      ><button class="btn" @click="locate">今天</button></template
    ><span class="grow" />
    <button
      class="btn diaryBtn"
      @click="syncDiary"
      :disabled="syncing"
      :title="syncInfo"
    >
      <Icon i="rotate-ccw" /> {{ syncing ? "同步中…" : "同步日记"
      }}<small v-if="syncInfo.startsWith('上次')"
        >{{ syncInfo.slice(16, 21)
        }}{{ syncInfo.includes(" · ") ? " · 待核对" : "" }}</small
      >
    </button>
    <select v-model="area" aria-label="筛选分类">
      <option value="">全部分类</option>
      <option v-for="(label, key) in areas" :value="key">{{ label }}</option>
    </select>
    <button class="btn" @click="hideDone = !hideDone">
      {{ hideDone ? "显示已完成" : "隐藏已完成" }}</button
    ><button
      class="primary"
      @click="open({ area: area || 'work', date: mode === 4 ? '' : focus })"
    >
      ＋ 新建任务
    </button>
  </div>
  <div v-if="mode < 2" class="row timelineTools">
    <div class="seg">
      <button
        v-for="(_, v) in ranges"
        :class="{ on: zoom === v }"
        @click="fit(v)"
      >
        {{ v }}
      </button>
    </div>
    <div class="seg">
      <button @click="fit('-')" title="缩小">−</button
      ><button @click="fit('标准')" title="还原比例">
        {{ Math.round((scale / 1.85) * 100) }}%</button
      ><button @click="fit('+')" title="放大">＋</button>
    </div>
    <button @click="locate" class="nowButton">定位现在</button>
    <span class="grow" />
    <button @click="allDay = !allDay">
      {{ allDay ? "收起全天" : "展开全天" }}
    </button>
    <button
      @click="open({ area: area || 'work', date: focus, repeat: '每周' })"
    >
      每周重复
    </button>
    <button
      class="btn"
      @dragover.prevent
      @drop.prevent="unschedule"
      @click="pool = !pool"
    >
      {{ pool ? "收起待定" : "待定任务" }} · {{ waiting.length }}
    </button>
  </div>
  <div v-if="mode < 2" class="scheduleRow">
    <div class="planner" :style="{ '--hour': scale * 60 + 'px' }">
      <div class="week" :style="{ '--days': dates.length }">
        <div class="weekrow">
          <small>日期</small
          ><button
            v-for="d in dates"
            :class="{ isToday: d === today }"
            @click="
              focus = d;
              mode = 0;
            "
          >
            {{ d.slice(5) }}　{{ "日一二三四五六"[new Date(d).getUTCDay()] }}
          </button>
        </div>
        <div v-if="allDay" class="weekrow full">
          <small>全天</small>
          <div
            v-for="d in dates"
            @dragover.prevent
            @drop.prevent="drop(d, undefined, $event.altKey)"
            @dblclick.self="create(d)"
          >
            <div
              v-for="x in items(d).filter((x) => !x.slots.length)"
              :title="actual(x)"
              class="calitem"
              :class="{ strike: x.status === 'done' }"
              @click="open(x)"
              draggable="true"
              @dragstart="
                dragging = x;
                slotIndex = -1;
              "
              @dragend="dragging = undefined"
            >
              <input
                type="checkbox"
                :checked="x.status === 'done'"
                @click.stop.prevent="toggle(x)"
              />{{ x.title }}
              <div v-if="actual(x)">{{ actual(x) }}</div>
              <button
                v-if="x.status === 'todo' && x.area !== 'shop'"
                @click.stop="run('start', x)"
              >
                开始执行</button
              ><button
                v-if="x.status === 'doing'"
                @click.stop="run('reset', x)"
              >
                撤销开始
              </button>
            </div>
            <button @click="create(d)">＋</button>
          </div>
        </div>
        <div ref="scroller" class="weekrow timing">
          <div class="hours">
            <small v-for="n in 24">{{ fmt((n - 1) * 60) }}</small>
            <span
              class="noon"
              :style="{ top: 750 * scale + 'px' }"
              v-if="scale > 0.7"
              >12:30</span
            ><span
              class="timeBadge"
              v-if="dates.includes(today)"
              :style="{ top: barTop }"
              >{{ fmt(minutes) }}</span
            >
          </div>
          <div
            v-for="d in dates"
            class="track"
            :class="{ isToday: d === today }"
            @click.self="create(d, minute($event))"
            @dragover.prevent
            @drop.prevent="drop(d, minute($event), $event.altKey)"
          >
            <div
              class="rest"
              :style="{ top: 750 * scale + 'px', height: 90 * scale + 'px' }"
            >
              午休
            </div>
            <div
              v-if="dates.includes(today)"
              class="timeLine"
              :class="{ current: d === today }"
              :style="{ top: barTop }"
            ></div>
            <div
              v-for="b in blocks(d)"
              :key="b.x.id + b.i"
              :data-id="b.x.id"
              class="calitem block"
              :class="[{ finished: b.x.status === 'done' }, b.x.area]"
              :style="{
                top: b.start * scale + 'px',
                height: Math.max(12, (b.end - b.start) * scale - 2) + 'px',
                left: (b.col * 100) / b.width + '%',
                width: 100 / b.width + '%',
              }"
              :title="[b.x.title, planned(b.x), actual(b.x)].join(' ')"
              @click.stop="open(b.x)"
              :draggable="!resize"
              @dragstart="
                dragging = b.x;
                slotIndex = b.i;
              "
              @dragend="
                dragging = undefined;
                slotIndex = -1;
              "
            >
              <input
                type="checkbox"
                :aria-label="'完成 ' + b.x.title"
                :checked="b.x.status === 'done'"
                @click.stop.prevent="toggle(b.x)"
              />
              <div class="slotClock" v-if="(b.end - b.start) * scale > 39">
                {{ fmt(b.start) }}–{{ fmt(b.end) }}
              </div>
              <b
                ><em v-if="b.x.calendarKind === 'meeting'">会议</em
                >{{ b.x.title }}</b
              >
              <button
                v-if="b.x.status === 'doing'"
                @click.stop="run('reset', b.x)"
                class="undoStart"
              >
                撤销开始
              </button>
              <button
                class="calstart"
                v-if="b.x.status === 'todo' && b.x.area !== 'shop'"
                @click.stop="run('start', b.x)"
                title="开始执行"
              >
                ▷
              </button>
              <div
                v-if="b.x.started && (b.end - b.start) * scale > 86"
                class="slotTimes"
              >
                {{ actual(b.x) }}
              </div>
              <div
                class="slotFoot"
                v-if="!b.x.calendarOnly && (b.end - b.start) * scale > 74"
              >
                <span class="grow">{{ b.x.subcategory || "未设置标签" }}</span
                ><span
                  >{{ shade(b.end - b.start) }}　{{
                    b.x.status === "done"
                      ? "完成"
                      : b.x.status === "doing"
                        ? "进行中"
                        : ""
                  }}</span
                >
              </div>
              <div
                class="handle"
                title="拖动调整结束时间"
                @click.stop
                @pointerdown.stop.prevent="stretch($event, b.x, b.i)"
                @dragstart.stop.prevent
              ></div>
            </div>
          </div>
        </div>
      </div>
    </div>
    <section
      class="pool"
      v-if="pool"
      @dragover.prevent
      @drop.prevent="unschedule"
    >
      <h3>待定任务</h3>
      <small>拖到日历排期，拖回这里取消排程</small>
      <Card v-for="x in waiting" :key="x.id" :x="x" />
    </section>
  </div>
  <div class="monthgrid" v-else-if="mode === 2">
    <strong v-for="n in '一二三四五六日'">周{{ n }}</strong>
    <section
      v-for="d in dates"
      :class="{ isToday: d === today }"
      @dragover.prevent
      @drop.prevent="drop(d, undefined, $event.altKey)"
    >
      <button @click="create(d)">{{ d.slice(5) }} ＋</button>
      <div
        class="calitem"
        :title="actual(x)"
        v-for="x in items(d)"
        @click="open(x)"
        :class="{ strike: x.status === 'done' }"
        draggable="true"
        @dragstart="dragging = x"
        @dragend="dragging = undefined"
      >
        <input
          type="checkbox"
          :checked="x.status === 'done'"
          @click.stop.prevent="toggle(x)"
        />{{ x.title }}
      </div>
    </section>
  </div>
  <div v-else class="calendarlist">
    <Card
      v-for="x in list.filter(
        (x) => mode === 3 || (!dayOf(x) && x.status !== 'done'),
      )"
      :x="x"
      :key="x.id"
    />
  </div>
</template>
