<script setup lang="ts">
import { computed, ref, watch } from "vue";
import {
  Icon,
  plus30,
  recipients,
  purchase,
  payDialog,
  draft as f,
  dialog,
  areas,
  groups,
  phases,
  reqs,
  projects,
  project,
  month,
  selected,
  opened,
  busy,
  run,
  error,
  today,
  page,
  db,
} from "./model";
import { options, accountList, categories, receipt } from "./preferences";
const account = ref(""),
  category = ref("");
const paid = ref<number | string>(""),
  correction = ref<number | string>("");
watch(purchase, () => {
  paid.value = "";
  account.value = options.value.account;
  const title = purchase.value?.title || "";
  category.value =
    purchase.value?.recipient === "宠物" || /猫粮|猫砂|狗粮|宠物/.test(title)
      ? "宠物"
      : /巧克力|面包|零食|咖啡|奶茶/.test(title)
        ? "零食"
        : title.includes("水果")
          ? "水果"
          : "日用品";
  setTimeout(() => payDialog.value?.querySelector("input")?.focus(), 10);
});
watch(
  f,
  () => (correction.value = f.value?.cents != null ? f.value.cents / 100 : ""),
);
async function checkout() {
  if (
    purchase.value &&
    paid.value !== "" &&
    (await run("complete", purchase.value, {
      bookAccount: account.value,
      bookCategory: category.value,
      cents: Math.round(Number(paid.value) * 100),
    }))
  )
    payDialog.value?.close();
}
const parents = computed(() =>
  f.value?.area === "life" ? projects.value : reqs.value,
);
const names: Record<string, string> = {
  task: "任务",
  clip: "剪贴",
  req: "需求",
  project: "项目",
};
function changeArea() {
  if (!f.value) return;
  Object.assign(f.value, { parent: "", module: "W2", group: 3 });
}
async function save() {
  const x = f.value!;
  x.title = x.title.trim();
  if (!x.title) {
    error.value = "请填写名称";
    return;
  }
  if (
    x.kind === "task" &&
    x.area === "shop" &&
    !x.version &&
    db.value.some(
      (y) =>
        !y.deleted &&
        y.kind === "task" &&
        y.area === "shop" &&
        y.title === x.title &&
        (y.recipient || "个人") === x.recipient &&
        y.status !== "done",
    )
  ) {
    error.value = "已在待买清单中";
    return;
  }
  if (
    x.kind === "task" &&
    x.parent &&
    x.area === "work" &&
    reqs.value.find((y) => y.id === x.parent)?.phase === "未开始" &&
    !x.version
  ) {
    error.value = "请先开启对应需求";
    return;
  }
  if (x.status === "done" && x.area === "shop")
    x.cents = Math.round(Number(correction.value) * 100);
  if (await run(x.version ? "edit" : "create", x)) {
    if (x.kind === "project") project.value = x.id;
    if (x.kind === "task" && x.area === "life" && !x.parent)
      project.value = "independent";
    if (x.kind === "req") {
      month.value = x.month;
      selected.value = "";
      if (x.phase !== "未开始") opened.value.push(x.id);
    }
    if (x.kind === "task" && x.parent) {
      if (x.area === "work") opened.value.push(x.parent);
      else project.value = x.parent;
    }
    if (
      page.value === 2 &&
      x.kind === "task" &&
      x.area === "work" &&
      x.module !== "W1"
    )
      month.value = (x.date || x.due || x.created || today.value).slice(0, 7);
    dialog.value?.close();
  }
}
async function remove() {
  if (
    confirm("移至回收站？下级内容会一同隐藏。") &&
    (await run("delete", f.value!))
  )
    dialog.value?.close();
}
</script>
<template>
  <dialog ref="dialog" @close="f = undefined">
    <form v-if="f" class="form" @submit.prevent="save">
      <div class="row">
        <h2 class="grow">
          {{ f.version ? "编辑" : "新建" }}{{ names[f.kind] }}
        </h2>
        <button type="button" @click="dialog?.close()"><Icon i="x" /></button>
      </div>
      <label
        >名称<input
          name="title"
          v-model="f.title"
          required
          maxlength="240"
          autofocus
      /></label>
      <template v-if="f.kind === 'req'">
        <label>需求编号<input v-model="f.number" placeholder="可选" /></label
        ><label
          >所属月份<input type="month" v-model="f.month" required
        /></label>
        <label
          >需求状态<select name="phase" v-model="f.phase">
            <option v-for="s in phases">{{ s }}</option>
          </select></label
        ><label>PRD 截止<input type="date" v-model="f.due" /></label>
      </template>
      <template v-if="f.kind === 'task'">
        <label
          >分类<select
            name="area"
            :disabled="db.some((y) => y.id === f?.id && y.area === 'shop')"
            v-model="f.area"
            @change="changeArea"
          >
            <option v-for="(n, k) in areas" :value="k">{{ n }}</option>
          </select></label
        >
        <template v-if="f.area === 'shop'">
          <label
            >购买对象<select name="recipient" v-model="f.recipient">
              <option v-for="n in recipients">{{ n }}</option>
            </select></label
          >
          <label v-if="f.status === 'done'"
            >实付金额<input
              type="number"
              name="correction"
              step="0.01"
              min="0"
              max="999999999.99"
              v-model="correction"
              required
          /></label>
          <small v-if="f.done">购买于 {{ f.done }}</small></template
        >
        <template v-if="f.area === 'work'">
          <label
            >工作区<select
              v-model="f.module"
              name="module"
              @change="
                f.group = 0;
                f.parent = '';
              "
            >
              <option value="W1">W1 需求</option>
              <option value="W2">W2 业务</option>
              <option value="W3">W3 提效</option>
            </select></label
          >
          <label
            >分组<select v-model="f.group" name="group">
              <option v-for="(n, i) in groups[f.module]" :value="i">
                {{ n }}
              </option>
            </select></label
          >
        </template>
        <label
          v-if="f.area === 'life' || (f.area === 'work' && f.module === 'W1')"
          >{{ f.area === "life" ? "生活项目" : "所属需求"
          }}<select
            name="parent"
            v-model="f.parent"
            :required="f.area === 'work'"
          >
            <option value="">
              {{ f.area === "life" ? "独立事项" : "选择已开启的需求" }}
            </option>
            <option
              v-for="x in parents"
              :value="x.id"
              :disabled="x.phase === '未开始' && x.kind === 'req'"
            >
              {{ x.title }}
            </option>
          </select></label
        >
        <label
          >安排日期<input
            name="date"
            type="date"
            v-model="f.date"
            :required="!!f.slots.length || !!f.repeat"
        /></label>
        <div v-for="(s, i) in f.slots" class="row">
          <label
            >开始<input
              required
              name="start"
              type="time"
              v-model="s.startTime"
              @input="
                ($event.target as HTMLInputElement).value &&
                (s.endTime = plus30(($event.target as HTMLInputElement).value))
              " /></label
          ><label v-if="s.endTime === '24:00'"
            >结束<input name="end" v-model="s.endTime" required /></label
          ><label v-else
            >结束<input
              required
              name="end"
              type="time"
              v-model="s.endTime" /></label
          ><button type="button" @click="f.slots.splice(i, 1)">移除</button>
        </div>
        <button
          type="button"
          class="btn"
          @click="
            f.date ||= today;
            f.slots.push({ startTime: '09:00', endTime: '09:30' });
          "
        >
          ＋ 添加时段
        </button>
        <label
          >完成期限<input name="due" type="datetime-local" v-model="f.due"
        /></label>
        <label
          >重复<select v-model="f.repeat">
            <option value="">不重复</option>
            <option>每天</option>
            <option>每周</option>
            <option>每月</option>
          </select></label
        >
        <details>
          <summary>更多信息</summary>
          <label>目标<input v-model="f.goal" /></label
          ><label>标签<input v-model="f.subcategory" /></label
          ><label>优先级<input v-model="f.priority" /></label
          ><label
            >预估小时<input type="number" step="any" v-model="f.estimate"
          /></label>
        </details>
      </template>
      <label v-if="f.kind === 'clip'"
        >标签<input v-model="f.subcategory"
      /></label>
      <label
        >{{ f.kind === "clip" ? "正文" : "备注"
        }}<textarea
          v-model="f.notes"
          :required="f.kind === 'clip'"
          :rows="f.kind === 'clip' ? 8 : 3"
        />
      </label>
      <div class="row">
        <button
          type="button"
          v-if="f.status === 'doing'"
          @click="
            run('reset', f).then((ok) => {
              if (ok) dialog?.close();
            })
          "
        >
          撤销开始
        </button>
        <button type="button" v-if="f.version" class="danger" @click="remove">
          移入回收站</button
        ><span class="grow" /><button type="button" @click="dialog?.close()">
          取消</button
        ><button class="primary" :disabled="busy">保存</button>
      </div>
      <small class="late">{{ error }}</small>
    </form>
  </dialog>
  <dialog ref="payDialog" @close="purchase = undefined">
    <form class="form" v-if="purchase" @submit.prevent="checkout">
      <h2>确认购买</h2>
      <p>{{ purchase.recipient || "个人" }} · {{ purchase.title }}</p>
      <label
        >实付金额<input
          name="paid"
          inputmode="decimal"
          type="number"
          required
          min="0"
          max="999999999.99"
          step="0.01"
          placeholder="人民币（元）"
          v-model="paid" /></label
      ><label
        >付款账户<select v-model="account">
          <option v-for="a in accountList">{{ a }}</option>
        </select></label
      >
      <label
        >支出分类<select v-model="category">
          <option v-for="a in categories">{{ a }}</option>
        </select></label
      >
      <small>{{
        receipt.some((x) => x.id === purchase?.id && x.state === "review")
          ? "曾经入账，请核对原账单，不会重复写入。"
          : "确认后记录购买时间。启用账本适配器后才会提交支出"
      }}</small>
      <div class="row">
        <button type="button" @click="payDialog?.close()">取消</button>
        <div class="grow" />
        <button class="primary" :disabled="busy">确认购买</button>
      </div>
      <small class="late">{{ error }}</small>
    </form>
  </dialog>
</template>
