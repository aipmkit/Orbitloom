<script setup lang="ts">
import { ref, watch, computed } from "vue";
import { db, q, open, toast } from "./model";
type Log = {
  seq: number;
  time: string;
  source: string;
  action: string;
  title: string;
  message: string;
  id: string;
};
const rows = ref<Log[]>([]),
  filter = ref("");
const actions: Record<string, string> = {
  create: "新建",
  edit: "调整",
  report: "反馈",
  start: "开始",
  reset: "撤销开始",
  complete: "完成",
  restore: "恢复",
  undo: "撤销完成",
};
const shown = computed(() =>
  rows.value.filter(
    (x) =>
      (!filter.value || x.source === filter.value) &&
      [x.message, x.title].join(" ").includes(q.value),
  ),
);
async function load() {
  try {
    const r = await fetch("/api/activity");
    if (!r.ok) throw Error();
    rows.value = await r.json();
  } catch {
    toast("暂时无法读取动态");
  }
}
watch(db, load, { immediate: true });
function detail(id: string) {
  const x = db.value.find((x) => x.id === id);
  if (x) open(x);
}
defineExpose({
  scope: computed(() => ({
    rows: [...new Set(shown.value.map((e) => e.id))].flatMap((id) =>
      db.value.filter((x) => x.id === id),
    ),
    label: filter.value,
  })),
});
</script>
<template>
  <div class="row intro">
    <div class="seg">
      <button
        v-for="n in [
          '',
          'MausBot',
          'Codex',
          '秩序',
          '秩序 AI',
          'Obsidian',
          '本地需求',
        ]"
        :class="{ on: filter === n }"
        @click="filter = n"
      >
        {{ n || "全部" }}
      </button>
    </div>
    <small>最近 200 条任务更新</small>
  </div>
  <div class="box records">
    <div v-if="!shown.length" class="blank">暂无相关动态</div>
    <div v-for="x in shown" :key="x.seq" class="line" @click="detail(x.id)">
      <small>{{ x.time }}</small
      ><b>{{ x.source }}</b
      ><span class="pill p3">{{ actions[x.action] || x.action }}</span>
      <div class="grow">
        {{ x.title }}
        <p v-if="x.message">{{ x.message }}</p>
      </div>
    </div>
  </div>
</template>
