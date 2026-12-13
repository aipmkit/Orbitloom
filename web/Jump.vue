<script setup lang="ts">
import { computed, ref, nextTick, onBeforeUnmount } from "vue";
import { Icon, tasks, open, planned, route } from "./model";
import { syncNow } from "./preferences";
const props = defineProps<{ tabs: string[]; icons: string[] }>();
const emit = defineEmits<{ settings: [index: number] }>();
const box = ref<HTMLDialogElement>(),
  query = ref(""),
  focus = ref(0);
const choices = computed(() => {
  const keys = query.value.toLowerCase().trim();
  const pages = props.tabs.map((label, i) => ({
    label,
    icon: props.icons[i],
    note: "打开",
    go: () => route(i, 1),
  }));
  const actions = [
    { label: "立即同步日记", icon: "rotate-ccw", note: "操作", go: syncNow },
    {
      label: "切换主题",
      icon: "sun",
      note: "设置",
      go: () => emit("settings", 0),
    },
    {
      label: "同步设置",
      icon: "clock",
      note: "设置",
      go: () => emit("settings", 1),
    },
  ];
  const matched = keys
    ? tasks.value
        .filter((t) => t.title.toLowerCase().includes(keys))
        .map((t) => ({
          label: t.title,
          icon: "circle",
          note: planned(t) || "任务",
          go: () => open(t),
        }))
    : [];
  return [...pages, ...actions]
    .filter((x) => x.label.toLowerCase().includes(keys))
    .concat(matched)
    .slice(0, 30);
});
function show() {
  query.value = "";
  focus.value = 0;
  box.value?.showModal();
  box.value?.querySelector("input")?.focus();
}
function step(dir: number) {
  const n = choices.value.length;
  if (!n) return;
  focus.value = (focus.value + dir + n) % n;
  nextTick(() =>
    box.value?.querySelector(".hot")?.scrollIntoView({ block: "nearest" }),
  );
}
function launch(i: number) {
  if (choices.value[i]) {
    box.value?.close();
    choices.value[i].go();
  }
}
function key(e: KeyboardEvent) {
  if (
    (e.metaKey || e.ctrlKey) &&
    e.key.toLowerCase() === "k" &&
    !document.querySelector("dialog[open]")
  ) {
    e.preventDefault();
    show();
  }
}
window.addEventListener("keydown", key);
onBeforeUnmount(() => window.removeEventListener("keydown", key));
defineExpose({ show });
</script>
<template>
  <dialog
    class="jumpBox"
    aria-label="快速查找"
    ref="box"
    @click.self="box?.close()"
  >
    <input
      placeholder="搜索任务、页面或操作"
      v-model="query"
      @input="focus = 0"
      @keydown.down.prevent="step(1)"
      @keydown.up.prevent="step(-1)"
      @keydown.enter.prevent="!$event.isComposing && launch(focus)"
    />
    <div>
      <button
        v-for="(x, i) in choices"
        :key="i"
        class="row"
        :class="{ hot: i === focus }"
        @click="launch(i)"
      >
        <Icon :i="x.icon" /><span class="grow">{{ x.label }}</span
        ><small>{{ x.note }}</small>
      </button>
      <p v-if="!choices.length">没有匹配结果</p>
    </div>
    <small>↑ ↓ 选择　 ↵ 打开　 Esc 关闭</small>
  </dialog>
</template>
