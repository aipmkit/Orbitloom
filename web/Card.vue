<script setup lang="ts">
import {
  Item,
  money,
  Icon,
  open,
  toggle,
  run,
  planned,
  actual,
  dragging,
  parentOf,
  today,
} from "./model";
import { receipt, bookLabels } from "./preferences";
defineProps<{ x: Item }>();
</script>
<template>
  <article
    class="task"
    :class="{ isDone: x.status === 'done' }"
    :data-id="x.id"
    draggable="true"
    @dragstart="dragging = x"
    @dragend="dragging = undefined"
    @click="x.area === 'shop' ? toggle(x) : open(x)"
  >
    <div class="row">
      <button
        class="tick"
        :title="x.status === 'done' ? '撤销完成' : '完成'"
        @click.stop="toggle(x)"
      >
        <Icon :i="x.status === 'done' ? 'circle-check' : 'circle'" /></button
      ><strong class="grow" :class="{ strike: x.status === 'done' }">{{
        x.title
      }}</strong>
      <button
        v-if="x.status === 'todo' && x.area !== 'shop'"
        title="开始执行"
        @click.stop="run('start', x)"
      >
        <Icon i="circle-play" /></button
      ><button v-if="x.status === 'doing'" class="btn" @click.stop="toggle(x)">
        结束
      </button>
      <button title="编辑" @click.stop="open(x)"><Icon i="pencil" /></button>
    </div>
    <div class="detail">
      <small v-if="x.area === 'shop'"
        >{{ x.recipient || "个人"
        }}{{ x.cents != null ? " · 实付 " + money(x.cents) : ""
        }}{{ x.notes ? " · " + x.notes : "" }}</small
      >
      <button
        class="cancel-start"
        v-if="x.status === 'doing'"
        @click.stop="run('reset', x)"
      >
        撤销开始
      </button>
      <small class="actual" v-if="x.feedback">进展 · {{ x.feedback }}</small
      ><small v-if="parentOf(x)">{{ parentOf(x)?.title }}</small
      ><small v-if="planned(x)">{{ planned(x) }} {{ x.repeat }}</small>
      <small
        v-if="x.due"
        :class="{ late: x.status !== 'done' && x.due.slice(0, 10) < today }"
        >截止 {{ x.due.replace("T", " ") }}</small
      >
      <small
        v-if="x.area === 'shop' && receipt.some((b) => b.id === x.id)"
        class="bookFlag"
        >{{ bookLabels[receipt.find((b) => b.id === x.id)!.state] }}</small
      >
      <small v-if="actual(x)" class="actual">{{ actual(x) }}</small>
    </div>
  </article>
</template>
