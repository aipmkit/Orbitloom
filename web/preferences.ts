import { ref, watch, computed } from "vue";
import { theme, refresh, toast } from "./model";
export const skins = [
  ["松石", "#ecf6ef", "#187a63", "#62b79e", "#fff1c9"],
  ["深林", "#122620", "#8cdec5", "#367265", "#d7f7d8"],
  ["随系统", "#eceff5", "#60738a", "#35445b", "#fafbfd"],
  ["晴空", "#e6f2ff", "#356bd8", "#88bbf6", "#fff9d9"],
  ["曜石金", "#191919", "#f2ce86", "#9e7945", "#ffe09c"],
  ["暮紫", "#f1ecff", "#7754c7", "#afa0e9", "#ffedce"],
  ["云霞", "#ffede8", "#bd5146", "#f39d88", "#fff3cb"],
  ["午夜蓝", "#111a32", "#96b9ff", "#486eb3", "#eef5ff"],
  ["纸墨", "#f4f2ed", "#413f39", "#aba594", "#fff"],
];
export const options = ref({
  motion: true,
  compact: false,
  badges: true,
  landscape: true,
  large: false,
  account: "现金",
  ...JSON.parse(localStorage.zhPrefs || "{}"),
});
watch(
  options,
  (v) => {
    localStorage.zhPrefs = JSON.stringify(v);
    for (const k of ["motion", "compact", "badges", "landscape", "large"])
      document.body.dataset[k] = String(v[k]);
  },
  { deep: true, immediate: true },
);
watch(
  theme,
  (i) => {
    document.body.dataset.skin = String(i);
  },
  { immediate: true },
);
export const receipt = ref<{ id: string; state: string; title: string }[]>([]);
export const bookLabels: Record<string, string> = {
  booked: "已入账",
  review: "请核对账本",
  checking: "正在核对",
  pending: "等待入账",
  free: "零元免记",
};
export const accountList = ["现金", "储蓄卡", "信用卡"];
export const categories = [
  "日用品",
  "零食",
  "水果",
  "三餐",
  "宠物",
  "衣服",
  "电器数码",
  "请客送礼",
  "学习",
  "医疗",
  "其它",
];
export const prefs = ref({ automatic: true, minutes: 60 }),
  last = ref<any>({}),
  syncing = ref(false),
  errorMessage = ref(""),
  saving = ref(false);
export async function fetchInfo() {
  try {
    const [a, b, c] = await Promise.all(
      ["preferences", "diary", "books"].map(async (key) => {
        const r = await fetch("/api/" + key);
        if (!r.ok) throw Error();
        return r.json();
      }),
    );
    if (!saving.value) prefs.value = a;
    if (!syncing.value) last.value = b;
    receipt.value = c;
  } catch {
    errorMessage.value = "无法读取本机服务，请重试";
  }
}
export async function savePrefs(key: string, value: boolean | number) {
  if (saving.value) return;
  saving.value = true;
  errorMessage.value = "";
  try {
    const r = await fetch("/api/preferences", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Zhixu-Sync": "1" },
      body: JSON.stringify({ ...prefs.value, [key]: value }),
    });
    if (!r.ok) throw Error();
    prefs.value = await r.json();
  } catch {
    errorMessage.value = "设置未保存，请重试";
  } finally {
    saving.value = false;
  }
}
export async function syncNow() {
  if (syncing.value) return;
  syncing.value = true;
  errorMessage.value = "";
  try {
    const r = await fetch("/api/diary", {
      method: "POST",
      headers: { "X-Zhixu-Sync": "1" },
    });
    const d = await r.json();
    if (!r.ok) throw Error(d.error);
    last.value = d;
    await refresh();
    toast(d.message);
  } catch (e) {
    errorMessage.value = e instanceof Error ? e.message : "同步失败";
    toast(errorMessage.value);
  } finally {
    syncing.value = false;
  }
}
export const conflicts = computed(() =>
  receipt.value.filter((x) => x.state === "review"),
);
let check = 0;
async function checkBooks() {
  try {
    const r = await fetch("/api/books");
    if (r.ok) receipt.value = await r.json();
  } catch {}
  window.clearTimeout(check);
  check = window.setTimeout(
    checkBooks,
    receipt.value.some((x) => ["pending", "checking"].includes(x.state))
      ? 1300
      : 9000,
  );
}
window.addEventListener("zhixu-change", checkBooks);
checkBooks();
