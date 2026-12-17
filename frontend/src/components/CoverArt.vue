<script setup lang="ts">
import { computed, ref, useId } from 'vue'
import type { Artwork } from '../types'
import { coverHue } from '../lib/format'
const props = withDefaults(defineProps<{ variant?: Artwork; label?: string; seed?: string; src?: string }>(), { variant: 'cloud', label: '' })
const failedSrc = ref<string>()
const id = useId().replace(/:/g, '')
const themes: Record<
  Artwork,
  { base: [string, string]; orbA: string; orbB: string; ink: string }
> = {
  cloud: {
    base: ['#dbeafe', '#bfdbfe'],
    orbA: '#60a5fa',
    orbB: '#c4b5fd',
    ink: '#1e3a8a',
  },
  ocean: {
    base: ['#cffafe', '#bfdbfe'],
    orbA: '#06b6d4',
    orbB: '#2563eb',
    ink: '#0f172a',
  },
  moon: {
    base: ['#1e1b4b', '#312e81'],
    orbA: '#818cf8',
    orbB: '#38bdf8',
    ink: '#e0e7ff',
  },
  mountain: {
    base: ['#d1fae5', '#e0f2fe'],
    orbA: '#10b981',
    orbB: '#0ea5e9',
    ink: '#064e3b',
  },
  sun: {
    base: ['#fef3c7', '#fde68a'],
    orbA: '#f97316',
    orbB: '#fb7185',
    ink: '#7c2d12',
  },
  city: {
    base: ['#ede9fe', '#dbeafe'],
    orbA: '#8b5cf6',
    orbB: '#38bdf8',
    ink: '#312e81',
  },
}
const palette = computed(() => {
  if (!props.seed) return themes[props.variant]
  const hue = coverHue(props.seed)
  const companion = (hue + 48) % 360
  return {
    base: [`hsl(${hue} 61% 27%)`, `hsl(${companion} 60% 18%)`],
    orbA: `hsl(${hue} 81% 71%)`,
    orbB: `hsl(${companion} 81% 56%)`,
    ink: 'white',
  }
})
</script>
<template>
  <img
    v-if="src && src !== failedSrc"
    :key="src"
    class="cover-art"
    :src="src"
    :alt="label"
    loading="lazy"
    decoding="async"
    @error="failedSrc = src"
  />
  <svg
    v-else
    class="cover-art"
    viewBox="0 0 200 200"
    preserveAspectRatio="xMidYMid slice"
    :role="label ? 'img' : undefined"
    :aria-label="label || undefined"
    :aria-hidden="label ? undefined : true"
  >
    <defs>
      <linearGradient :id="`${id}-bg`" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" :stop-color="palette.base[0]" />
        <stop offset="100%" :stop-color="palette.base[1]" />
      </linearGradient>
      <radialGradient :id="`${id}-a`" cx="25%" cy="22%" r="65%">
        <stop offset="0%" :stop-color="palette.orbA" stop-opacity="0.78" />
        <stop offset="100%" :stop-color="palette.orbA" stop-opacity="0" />
      </radialGradient>
      <radialGradient :id="`${id}-b`" cx="82%" cy="80%" r="68%">
        <stop offset="0%" :stop-color="palette.orbB" stop-opacity="0.72" />
        <stop offset="100%" :stop-color="palette.orbB" stop-opacity="0" />
      </radialGradient>
      <linearGradient :id="`${id}-sheen`" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="#ffffff" stop-opacity="0.45" />
        <stop offset="48%" stop-color="#ffffff" stop-opacity="0.04" />
        <stop offset="100%" stop-color="#000000" stop-opacity="0.08" />
      </linearGradient>
      <filter :id="`${id}-grain`" x="0%" y="0%" width="100%" height="100%">
        <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" stitchTiles="stitch" />
        <feColorMatrix type="saturate" values="0" />
      </filter>
    </defs>

    <rect width="200" height="200" :fill="`url(#${id}-bg)`" />
    <rect width="200" height="200" :fill="`url(#${id}-a)`" />
    <rect width="200" height="200" :fill="`url(#${id}-b)`" />

    <!-- Variant-specific minimalist geometric & vinyl motif -->
    <g v-if="variant === 'cloud'">
      <circle cx="100" cy="100" r="64" fill="white" fill-opacity="0.24" />
      <circle cx="100" cy="100" r="46" fill="none" stroke="white" stroke-opacity="0.55" stroke-width="1.2" />
      <circle cx="100" cy="100" r="16" fill="white" fill-opacity="0.55" />
    </g>
    <g v-else-if="variant === 'ocean'" fill="none" stroke="white">
      <circle cx="100" cy="100" r="72" stroke-opacity="0.32" stroke-width="1" />
      <circle cx="100" cy="100" r="54" stroke-opacity="0.48" stroke-width="1.2" />
      <circle cx="100" cy="100" r="36" stroke-opacity="0.62" stroke-width="1.4" />
      <circle cx="100" cy="100" r="10" fill="white" fill-opacity="0.7" stroke="none" />
    </g>
    <g v-else-if="variant === 'moon'">
      <circle cx="108" cy="96" r="56" fill="#eef2ff" fill-opacity="0.16" />
      <circle cx="100" cy="100" r="42" fill="#e0e7ff" fill-opacity="0.88" />
      <circle cx="116" cy="86" r="38" :fill="seed ? palette.base[0] : '#272463'" />
      <circle cx="100" cy="100" r="70" fill="none" stroke="white" stroke-opacity="0.18" stroke-width="1" />
    </g>
    <g v-else-if="variant === 'mountain'">
      <path d="M0 144 Q62 96 122 134 T200 118 V200 H0 Z" fill="white" fill-opacity="0.28" />
      <path d="M0 166 Q78 124 146 154 T200 148 V200 H0 Z" fill="white" fill-opacity="0.36" />
      <circle cx="136" cy="64" r="24" fill="white" fill-opacity="0.58" />
    </g>
    <g v-else-if="variant === 'sun'">
      <circle cx="100" cy="100" r="56" fill="white" fill-opacity="0.34" />
      <circle cx="100" cy="100" r="34" fill="#fffbeb" fill-opacity="0.82" />
      <path d="M24 152 H176" stroke="white" stroke-opacity="0.52" stroke-width="1.2" />
      <path d="M46 164 H154" stroke="white" stroke-opacity="0.35" stroke-width="1.2" />
    </g>
    <g v-else>
      <rect x="34" y="34" width="132" height="132" rx="22" fill="white" fill-opacity="0.16" stroke="white" stroke-opacity="0.45" stroke-width="1.2" />
      <circle cx="100" cy="100" r="38" fill="none" stroke="white" stroke-opacity="0.6" stroke-width="1.2" />
      <circle cx="100" cy="100" r="12" fill="white" fill-opacity="0.72" />
    </g>

    <!-- Subtle vinyl groove accent + organic film grain + glass sheen -->
    <circle cx="100" cy="100" r="84" fill="none" :stroke="palette.ink" stroke-opacity="0.15" stroke-width="1" />
    <rect width="200" height="200" :filter="`url(#${id}-grain)`" opacity="0.09" />
    <rect width="200" height="200" :fill="`url(#${id}-sheen)`" />
  </svg>
</template>

<style scoped>
img.cover-art { object-fit: cover; }
</style>
