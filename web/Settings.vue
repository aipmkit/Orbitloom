<script setup lang="ts">
import { ref, onBeforeUnmount, computed } from "vue";
import { Icon, theme } from "./model";
import {
  options,
  skins,
  prefs,
  last,
  syncing,
  savePrefs,
  syncNow,
  errorMessage,
  fetchInfo,
  saving,
  receipt,
  conflicts,
  accountList,
  bookLabels,
} from "./preferences";
const dialog = ref<HTMLDialogElement>(),
  tab = ref(0);
const tabs = ["外观与主题", "本地同步", "购物记账", "操作偏好"];
const switches = [
  ["motion", "界面动效", "切换、选中与完成时的过渡"],
  ["landscape", "今日风景", "在今日任务显示风景与进度概览"],
  ["badges", "显示数量", "在侧栏标记剩余任务"],
  ["compact", "紧凑排列", "缩减卡片间距，便于浏览长清单"],
  ["large", "大号文字", "放大任务标题和导航文字"],
];
function open(n = 0) {
  tab.value = n;
  errorMessage.value = "";
  dialog.value?.showModal();
  fetchInfo();
}
defineExpose({ open });
function key(e: KeyboardEvent) {
  if ((e.metaKey || e.ctrlKey) && e.key === ",") {
    e.preventDefault();
    open();
  }
}
window.addEventListener("keydown", key);
onBeforeUnmount(() => window.removeEventListener("keydown", key));
const chosen = computed(() => skins[theme.value]);
const next = computed(() => {
  const f = prefs.value.minutes * 60000;
  return new Date((Math.floor(Date.now() / f) + 1) * f).toLocaleTimeString(
    "zh-CN",
    { hour: "2-digit", minute: "2-digit" },
  );
});
</script>
<template>
  <dialog
    class="studio"
    ref="dialog"
    @click.self="dialog?.close()"
    aria-label="设置"
  >
    <div class="studioshell">
      <div class="studioNav">
        <h2>设置</h2>
        <button
          v-for="(title, i) in tabs"
          :key="title"
          @click="tab = i"
          :class="{ active: tab === i }"
        >
          <Icon :i="['sun', 'rotate-ccw', 'wallet', 'list-checks'][i]" />{{
            title
          }}
        </button>
        <span class="grow" /><small>秩序　/　本机</small>
      </div>
      <section class="studioContent">
        <div class="row studioTitle">
          <h2 class="grow">{{ tabs[tab] }}</h2>
          <button
            class="dismiss"
            aria-label="关闭设置"
            @click="dialog?.close()"
          >
            ×
          </button>
        </div>
        <div v-if="errorMessage" class="warn" role="alert">
          {{ errorMessage }}
        </div>
        <div class="studioPage" :key="tab">
          <template v-if="tab === 0">
            <div class="swatches">
              <button
                v-for="(s, i) in skins"
                :key="s[0]"
                :aria-pressed="theme === i"
                @click="theme = i"
                :style="{ '--p': s[1], '--q': s[2], '--r': s[3], '--u': s[4] }"
              >
                <span class="miniSky"><i /><b /><em /></span
                ><span class="row"
                  ><strong class="grow">{{ s[0] }}</strong
                  ><Icon v-if="theme === i" i="circle-check"
                /></span>
              </button>
            </div>
            <div class="row prefLine">
              <span class="grow">当前主题 · {{ chosen[0] }}</span
              ><button class="btn" @click="tab = 3">调整文字与动效</button>
            </div>
          </template>
          <template v-if="tab === 1">
            <div class="syncTile" aria-live="polite">
              <div class="row">
                <div class="syncDisc" :class="{ rotate: syncing }">
                  <Icon i="rotate-ccw" />
                </div>
                <div class="grow">
                  <b>{{
                    syncing
                      ? "正在同步…"
                      : last.issues?.length
                        ? "有变更待核对"
                        : last.time
                          ? "已同步到本机"
                          : "尚未同步"
                  }}</b
                  ><small>{{ last.time || "Obsidian ↔ 秩序" }}</small>
                </div>
                <button
                  class="primary"
                  :disabled="syncing || saving"
                  @click="syncNow"
                >
                  {{ syncing ? "同步中" : "立即同步" }}
                </button>
              </div>
              <div class="metrics">
                <div
                  v-for="(s, k) in {
                    created: '日记新增',
                    updated: '更新任务',
                    exported: '回写日记',
                    progress: '进度变更',
                  }"
                  :key="k"
                >
                  <strong>{{ last[k] ?? 0 }}</strong
                  ><small>{{ s }}</small>
                </div>
              </div>
            </div>
            <p v-for="m in last.issues" class="warn">{{ m }}</p>
            <div class="prefLine row">
              <div class="grow">
                <strong>自动同步</strong
                ><small>{{
                  prefs.automatic ? "下次计划 " + next : "已暂停，仍可手动同步"
                }}</small>
              </div>
              <button
                class="toggle"
                role="switch"
                aria-label="自动同步"
                :aria-checked="prefs.automatic"
                :disabled="saving"
                @click="savePrefs('automatic', !prefs.automatic)"
              ></button>
            </div>
            <div class="prefLine row">
              <strong class="grow">同步频率</strong
              ><select
                aria-label="同步频率"
                :value="prefs.minutes"
                :disabled="saving"
                @change="
                  savePrefs(
                    'minutes',
                    Number(($event.target as HTMLSelectElement).value),
                  )
                "
              >
                <option v-for="m in [5, 15, 30, 60, 120, 240]" :value="m">
                  {{
                    m === 60
                      ? "每小时整点"
                      : m > 60
                        ? "每 " + m / 60 + " 小时"
                        : "每 " + m + " 分钟"
                  }}
                </option>
              </select>
            </div>
            <div class="prefLine">
              <strong>工作日记 · 默认从首次同步当天开始</strong
              ><small
                >只识别「时间 任务」，如「14:00–15:00
                整理周报」。感想写在下一行，只留在
                Obsidian。设备休眠期间可能延迟。</small
              >
            </div>
          </template>
          <template v-if="tab === 2">
            <div class="syncTile row">
              <div class="syncDisc"><Icon i="wallet" /></div>
              <div>
                <b>ezBookkeeping</b
                ><small
                  >默认仅记录购买。配置本机账本适配器后可同步支出，零元跳过。</small
                >
              </div>
            </div>
            <div class="prefLine row">
              <strong class="grow">网页默认付款账户</strong
              ><select v-model="options.account" aria-label="默认付款账户">
                <option v-for="a in accountList">{{ a }}</option>
              </select>
            </div>
            <div class="prefLine">
              <strong>记账记录 · {{ receipt.length }}</strong
              ><small
                >撤销购买或修改已入账金额，原账单保留，请在资金管理核对。重复确认同一任务不会再扣一笔。</small
              >
            </div>
            <div v-for="x in receipt" :key="x.id" class="row bill">
              <span class="grow">{{ x.title }}</span
              ><b :class="{ warn: x.state === 'review' }">{{
                bookLabels[x.state]
              }}</b>
            </div>
            <div v-if="conflicts.length" class="warn">
              {{ conflicts.length }} 笔需要核对
            </div>
          </template>
          <template v-if="tab === 3">
            <div v-for="s in switches" class="prefLine row">
              <div class="grow">
                <strong>{{ s[1] }}</strong
                ><small>{{ s[2] }}</small>
              </div>
              <button
                class="toggle"
                role="switch"
                :aria-label="s[1]"
                :aria-checked="options[s[0]]"
                @click="options[s[0]] = !options[s[0]]"
              />
            </div>
            <div class="prefLine row">
              <span class="grow">查找任务、页面或操作</span><kbd>⌘ K</kbd>
            </div>
            <div class="prefLine row">
              <span class="grow">快速打开设置</span><kbd>⌘ ,</kbd>
            </div>
          </template>
        </div>
      </section>
    </div>
  </dialog>
</template>
