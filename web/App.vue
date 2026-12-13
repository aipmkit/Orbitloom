<script setup lang="ts">
import { ref, watch, computed } from "vue";
import Jump from "./Jump.vue";
const jump = ref<InstanceType<typeof Jump>>();
import Settings from "./Settings.vue";
import { options, skins, receipt, conflicts } from "./preferences";
const settings = ref<InstanceType<typeof Settings>>();
import Assistant from "./Assistant.vue";
import { type Scope } from "./assist";
const current = ref<{ scope: Scope }>();
const panel = ref(
  localStorage.zhixuPanel
    ? localStorage.zhixuPanel === "on"
    : innerWidth >= 1280,
);
watch(panel, (n) => (localStorage.zhixuPanel = n ? "on" : "off"));
import History from "./History.vue";
import Board from "./Board.vue";
import Calendar from "./Calendar.vue";
import Editor from "./Editor.vue";
import {
  db,
  page,
  view,
  theme,
  Icon,
  collapsed,
  month,
  selected,
  reqs,
  opened,
  q,
  notice,
  route,
  open,
  refresh,
  run,
  daily,
  tasks,
  pending,
  busy,
} from "./model";
const tabs = [
    "今日任务",
    "时间面板",
    "工作区",
    "生活区",
    "购物清单",
    "高频剪贴",
    "资金管理",
    "任务动态",
  ],
  icons = [
    "sunrise",
    "calendar-days",
    "briefcase-business",
    "house",
    "shopping-basket",
    "notebook-text",
    "wallet",
    "list-checks",
  ];
const book = ref(page.value === 6);
watch(page, (n) => {
  if (n === 6) book.value = true;
});
watch(page, (n) => {
  if (n === 6 && ledgerChanged.value) {
    bookKey.value++;
    ledgerChanged.value = false;
  }
});
const ledgerChanged = ref(false);
watch(
  () => receipt.value.filter((x) => x.state === "booked").length,
  (n, old) => {
    if (n !== old) ledgerChanged.value = true;
  },
);
const bookKey = ref(0);
const trash = ref<HTMLDialogElement>();
const counts = computed(() => [
  pending(daily.value).length,
  null,
  ...["work", "life", "shop"].map(
    (a) => pending(tasks.value.filter((x) => x.area === a)).length,
  ),
  null,
]);
watch(page, () => (document.title = "秩序 · " + tabs[page.value]), {
  immediate: true,
});
const kind = computed(() =>
  page.value === 2 && view.value === 1
    ? "req"
    : page.value === 3 && view.value
      ? "project"
      : page.value === 5
        ? "clip"
        : "task",
);
</script>
<template>
  <aside v-if="!collapsed">
    <div class="brand row">
      <svg class="logo" viewBox="0 0 40 40" aria-hidden="true">
        <defs>
          <linearGradient id="fold" x1="0" x2=".8" y1="0" y2="1">
            <stop stop-color="currentColor" stop-opacity=".5"/>
            <stop offset=".5" stop-color="currentColor"/>
            <stop offset="1" stop-color="currentColor" stop-opacity=".52"/>
          </linearGradient>
        </defs>
        <path fill="url(#fold)" d="M6 29 24 9h10L16 31H7Z"/>
        <path fill="currentColor" d="M6 15 11 9h23l-5 6H6Zm0 16 5-6h22l-5 6Z"/>
        <path class="nova" fill="currentColor" d="M31 15q.7 4.3 5 5-4.3.7-5 5-.7-4.3-5-5 4.3-.7 5-5Z"/>
      </svg><b class="grow">Orbitloom</b
      ><button @click="collapsed = true"><Icon i="panel-left" /></button>
    </div>
    <button class="row quickJump" @click="jump?.show()">
      <svg viewBox="0 0 24 24" stroke="currentColor" fill="none">
        <circle cx="10" cy="10" r="7" />
        <path d="M15 15l6 6" /></svg
      ><span class="grow">快速查找</span><kbd>⌘ K</kbd>
    </button>
    <nav>
      <template v-for="(n, i) in tabs"
        ><small v-if="i === 5">个人</small
        ><small v-if="i === 0 || i === 2">{{ i ? "任务" : "日程" }}</small>
        <button
          :aria-current="page === i ? 'page' : undefined"
          :class="{ on: page === i }"
          @click="route(i, 1)"
        >
          <Icon :i="icons[i]" /><span class="grow">{{ n }}</span
          ><b v-if="counts[i] != null">{{ counts[i] }}</b>
        </button>
        <template v-if="page === 2 && i === 2"
          ><button
            v-for="(s, j) in ['W1 需求', 'W2 业务', 'W3 提效']"
            class="sub"
            :class="{ chosen: view === j + 1 }"
            @click="route(2, j + 1)"
          >
            <Icon i="list-checks" />{{ s }}
          </button></template
        >
        <template v-if="page === 3 && i === 3"
          ><button
            v-for="(s, j) in ['生活进度', '个人项目']"
            class="sub"
            :class="{ chosen: view === j }"
            @click="route(3, j)"
          >
            {{ s }}
          </button></template
        ></template
      >
    </nav>
    <footer>
      <button class="studioOpen" title="设置 ⌘," @click="settings?.open()">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
          <path
            d="m10 2 4 0 1 3 2 1 3-.5 2 3.5-2 2v2l2 2-2 3.5-3-.5-2 1-1 3h-4l-1-3-2-1-3 .5L2 15l2-2v-2L2 9l2-3.5L7 6l2-1Z"
          />
          <circle cx="12" cy="12" r="3.5" /></svg
        >设置<span class="grow" /><i></i>{{ skins[theme]?.[0] }}
      </button>
      <button title="刷新" @click="refresh"><Icon i="rotate-ccw" /></button>
    </footer>
  </aside>
  <Settings ref="settings" /><Jump
    ref="jump"
    :tabs="tabs"
    :icons="icons"
    @settings="(i) => settings?.open(i)"
  />
  <main :class="{ withAI: panel }">
    <header>
      <button v-if="collapsed" @click="collapsed = false">
        <Icon i="panel-left" />
      </button>
      <h1>{{ tabs[page] }}</h1>
      <button v-if="collapsed" @click="settings?.open()">设置</button>
      <div class="seg" v-if="page === 2 || page === 3">
        <button
          v-for="(n, i) in page === 2
            ? ['进度', '需求', '业务', '提效']
            : ['进度', '项目']"
          :class="{ on: view === i }"
          @click="route(page, i)"
        >
          {{ n }}
        </button>
      </div>
      <span class="grow" /><small v-if="busy">保存中</small
      ><input
        v-if="page && page !== 6"
        type="search"
        id="search"
        v-model="q"
        placeholder="搜索"
      />
      <input
        v-if="page === 2 && view"
        type="month"
        id="month"
        v-model="month"
        @change="selected = ''"
      />
      <select
        v-if="kind === 'req'"
        v-model="selected"
        @change="selected && opened.push(selected)"
      >
        <option value="">全部需求</option>
        <option
          v-for="x in reqs.filter((x) => !month || x.month === month)"
          :value="x.id"
        >
          {{ x.title }}
        </option>
      </select>
      <a
        v-if="page === 6"
        class="btn"
        href="http://127.0.0.1:18724/desktop"
        target="_blank"
        rel="noopener noreferrer"
        >独立打开账本 ↗</a
      ><button v-if="page < 6" title="回收站" @click="trash?.showModal()">
        <Icon i="trash-2" />
      </button>
      <button
        v-if="page !== 1 && page < 6"
        class="primary"
        @click="open({ kind })"
      >
        ＋ 新建{{
          kind === "req"
            ? "需求"
            : kind === "project"
              ? "项目"
              : kind === "clip"
                ? "剪贴"
                : page === 4
                  ? "物品"
                  : "任务"
        }}
      </button>
      <button
        class="askOpen"
        title="打开秩序 AI"
        v-if="!panel"
        @click="panel = true"
      >
        <span>✦</span> 秩序 AI
      </button>
    </header>
    <button class="bookRibbon row" v-if="page === 6" @click="settings?.open(2)">
      <Icon i="shopping-basket" />购物记账　{{
        receipt.filter((x) => x.state === "booked").length
      }}
      笔已入账 <span class="grow" />{{
        conflicts.length ? conflicts.length + " 笔待核对" : "查看同步记录"
      }}
      ↗
    </button>
    <iframe
      v-if="book"
      :key="bookKey"
      v-show="page === 6"
      title="ezBookkeeping 资金管理"
      src="http://127.0.0.1:18724/desktop"
      allow="clipboard-write; fullscreen"
      referrerpolicy="no-referrer"
    ></iframe>
    <History ref="current" v-if="page === 7" /><Calendar
      ref="current"
      v-else-if="page === 1"
    /><Board ref="current" v-else-if="page !== 6" :key="page + '-' + view" />
  </main>
  <Assistant
    :visible="panel"
    :title="tabs[page]"
    :scope="current?.scope"
    @close="panel = false"
  />
  <Editor />
  <dialog ref="trash">
    <div class="row">
      <h2 class="grow">回收站</h2>
      <button @click="trash?.close()">关闭</button>
    </div>
    <div class="line" v-for="x in db.filter((y) => y.deleted)">
      <span class="grow">{{ x.title }}</span
      ><button @click="run('restore', x)">恢复</button>
    </div>
  </dialog>
  <div id="toast" aria-live="polite">{{ notice }}</div>
</template>
