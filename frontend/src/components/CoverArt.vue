<script setup lang="ts">
import { useId } from 'vue'
import type { Artwork } from '../types'
withDefaults(defineProps<{ variant?: Artwork; label?: string }>(), { variant: 'cloud', label: '' })
const id = useId().replace(/:/g, '')
const palette = {
  cloud: ['#b9ddf8', '#e4f3ff'],
  ocean: ['#78b6dc', '#cae6f4'],
  moon: ['#263e64', '#7e9fc8'],
  mountain: ['#9fbfc2', '#e3ece5'],
  sun: ['#e7c4a7', '#f7e8d5'],
  city: ['#9db4d1', '#e3ebf5'],
}
</script>
<template>
  <svg
    class="cover-art"
    viewBox="0 0 200 200"
    preserveAspectRatio="xMidYMid slice"
    :role="label ? 'img' : undefined"
    :aria-label="label || undefined"
    :aria-hidden="label ? undefined : true"
  >
    <defs>
      <linearGradient :id="id" x1="0" y1="0" x2="1" y2="1">
        <stop :stop-color="palette[variant][0]" />
        <stop offset="1" :stop-color="palette[variant][1]" />
      </linearGradient>
    </defs>
    <rect width="200" height="200" :fill="`url(#${id})`" />
    <g v-if="variant === 'cloud'" fill="white" opacity=".72">
      <circle cx="120" cy="75" r="24" />
      <circle cx="144" cy="82" r="19" />
      <circle cx="100" cy="86" r="16" />
      <rect x="91" y="80" width="66" height="18" rx="9" />
      <circle cx="51" cy="128" r="15" />
      <circle cx="70" cy="133" r="21" />
      <rect x="36" y="129" width="66" height="20" rx="10" />
    </g>
    <g v-else-if="variant === 'ocean'" fill="none" stroke="white" stroke-width="2" opacity=".7">
      <circle cx="145" cy="50" r="16" fill="white" stroke="none" />
      <path
        d="M-10 110Q40 86 85 110T210 110M-10 132Q40 108 85 132T210 132M-10 154Q40 130 85 154T210 154M-10 176Q40 152 85 176T210 176"
      />
    </g>
    <g v-else-if="variant === 'moon'">
      <circle cx="128" cy="62" r="32" fill="#ecf3e5" />
      <circle cx="140" cy="49" r="29" fill="#506d97" />
      <path d="M0 170L60 130 105 158 150 122 200 153V200H0Z" fill="#20395c" />
      <g fill="white" opacity=".7">
        <circle cx="42" cy="53" r="2" />
        <circle cx="85" cy="25" r="1.5" />
        <circle cx="164" cy="100" r="2" />
      </g>
    </g>
    <g v-else-if="variant === 'mountain'">
      <circle cx="145" cy="46" r="18" fill="#f8faf1" />
      <path d="M-20 180L75 57 167 180Z" fill="#698e98" />
      <path d="M65 180L147 90 220 180Z" fill="#9eb9b2" />
      <path d="M75 57L49 91 77 82 94 82Z" fill="#edf4ef" />
      <path d="M0 174Q82 152 200 183V200H0" fill="#cbded2" />
    </g>
    <g v-else-if="variant === 'sun'">
      <circle cx="108" cy="90" r="43" fill="#fff7d9" />
      <path d="M0 135Q50 109 100 138T200 145V200H0" fill="#b9b7ab" />
      <path d="M0 163Q65 135 135 166T200 173V200H0" fill="#dbd1ba" />
    </g>
    <g v-else fill="#6685aa" opacity=".5">
      <rect x="12" y="105" width="28" height="95" />
      <rect x="48" y="68" width="35" height="132" />
      <rect x="92" y="100" width="25" height="100" />
      <rect x="126" y="43" width="30" height="157" />
      <rect x="166" y="86" width="30" height="114" />
      <circle cx="45" cy="39" r="14" fill="white" opacity="1" />
    </g>
    <circle cx="100" cy="102" r="68" stroke="white" fill="none" opacity=".22" />
    <circle cx="100" cy="102" r="58" stroke="white" fill="none" opacity=".18" />
    <path d="M20 24h24M20 29h15" stroke="white" opacity=".65" stroke-width="2" />
    <text
      x="20"
      y="185"
      fill="white"
      font-size="9"
      font-family="sans-serif"
      letter-spacing="3"
      opacity=".85"
    >
      SHIYIN / SOUND
    </text>
  </svg>
</template>
