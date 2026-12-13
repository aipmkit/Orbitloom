<script setup lang="ts">
import { computed } from "vue";
import { daily, today } from "./model";
const n = computed(() => daily.value.filter((x) => x.status === "done").length);
const day = computed(() =>
  new Date(today.value + "T12:00").toLocaleDateString("zh-CN", {
    month: "long",
    day: "numeric",
    weekday: "long",
  }),
);
</script>
<template>
  <div class="horizon">
    <svg
      class="scape"
      viewBox="0 0 920 160"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="sky" x2="0" y2="1">
          <stop stop-color="var(--sky)" />
          <stop offset="1" stop-color="var(--haze)" />
        </linearGradient>
        <linearGradient id="mist">
          <stop stop-color="var(--side)" />
          <stop offset=".3" stop-color="var(--side)" stop-opacity=".86" />
          <stop offset=".72" stop-color="var(--side)" stop-opacity="0" />
        </linearGradient>
        <linearGradient id="ridge" x2=".1" y2="1">
          <stop stop-color="currentColor" />
          <stop offset="1" stop-color="var(--haze)" />
        </linearGradient>
        <pattern id="water" width="79" height="8" patternUnits="userSpaceOnUse">
          <path d="M3 2h33m19 4h16" stroke="var(--haze)" stroke-width="1.2" />
        </pattern>
      </defs>
      <path fill="url(#sky)" d="M0 0H920V160H0z" />
      <g class="sunGlow" fill="var(--sun)">
        <circle cx="696" cy="67" r="60" opacity=".08" />
        <circle cx="696" cy="67" r="44" opacity=".16" />
        <circle cx="696" cy="67" r="30" />
      </g>
      <path
        fill="url(#ridge)"
        opacity=".29"
        d="M240 112L375 60 422 72 510 32 536 48 556 47 607 74 655 89 711 76 751 57 787 70 841 34 920 46V128H240Z"
      />
      <path
        fill="url(#ridge)"
        opacity=".54"
        d="M160 112Q270 53 344 70T473 80Q532 49 586 79T717 98L838 57 920 75V128H160Z"
      />
      <path
        fill="currentColor"
        opacity=".51"
        d="M490 115Q596 99 704 102C790 102 799 84 852 73L920 44V117Z"
      />
      <path fill="var(--sky)" d="M0 112H920V160H0z" />
      <path fill="url(#water)" opacity=".36" d="M0 112H920V160H0z" />
      <path
        fill="var(--sun)"
        opacity=".75"
        d="M661 115h73l-55 3 37 2-22 2 12 3-37-3 36-4z"
      />
      <path
        fill="currentColor"
        opacity=".54"
        d="M0 140V66C240 122 316 54 457 86Q520 105 619 117L471 122Z"
      />
      <path
        fill="currentColor"
        opacity=".8"
        d="M0 160V115C308 75 433 119 585 129L480 132 606 160ZM691 160Q770 122 830 117T920 89V160Z"
      />
      <g
        stroke="currentColor"
        stroke-width="1.8"
        fill="none"
        stroke-linecap="round"
        class="birds"
      >
        <path
          d="M577 38q6 0 9 5 2-7 9-8M602 29q5 0 8 4 2-5 7-6M609 48q4-1 6 3 2-4 6-4"
        />
      </g>
      <path fill="url(#mist)" d="M0 0H920V160H0z" />
    </svg>
    <div class="horizonInfo">
      <strong>{{ day }}</strong>
      <div class="row">
        <span
          >已完成 <b>{{ n }}</b> / {{ daily.length }}</span
        ><i />
        <span>{{
          daily.length === 0
            ? "暂无安排"
            : n === daily.length
              ? "今天的安排已全部完成"
              : "还剩 " + (daily.length - n) + " 项"
        }}</span>
      </div>
      <div class="meter">
        <i :style="{ width: (100 * n) / (daily.length || 1) + '%' }" />
      </div>
    </div>
  </div>
</template>
