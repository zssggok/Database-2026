<script setup lang="ts">
import { usePlayerStore } from '../stores/player'
const player = usePlayerStore()
</script>
<template>
  <svg class="hero-art" viewBox="0 0 480 280" aria-hidden="true">
    <defs>
      <linearGradient id="hero-sleeve-grad" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="var(--hero-sleeve-a, #93c5fd)" />
        <stop offset="55%" stop-color="var(--hero-sleeve-b, #dbeafe)" />
        <stop offset="100%" stop-color="var(--hero-sleeve-c, #e0e7ff)" />
      </linearGradient>
      <radialGradient id="hero-disc-sheen" cx="35%" cy="25%" r="75%">
        <stop offset="0%" stop-color="#ffffff" stop-opacity="0.22" />
        <stop offset="45%" stop-color="#ffffff" stop-opacity="0.02" />
        <stop offset="100%" stop-color="#000000" stop-opacity="0.32" />
      </radialGradient>
      <radialGradient id="hero-orb" cx="50%" cy="50%" r="50%">
        <stop offset="0%" stop-color="var(--hero-orb, #60a5fa)" stop-opacity="0.36" />
        <stop offset="100%" stop-color="var(--hero-orb, #60a5fa)" stop-opacity="0" />
      </radialGradient>
      <filter id="hero-shadow" x="-15%" y="-15%" width="140%" height="140%">
        <feDropShadow dx="0" dy="14" stdDeviation="14" flood-color="#0f172a" flood-opacity="0.14" />
      </filter>
    </defs>

    <!-- Soft ambient light behind record -->
    <circle cx="305" cy="145" r="132" fill="url(#hero-orb)" />

    <!-- Spinning vinyl record emerging from sleeve -->
    <g class="hero-vinyl" :class="{ spinning: player.playing }">
      <circle cx="322" cy="146" r="94" fill="#181c24" filter="url(#hero-shadow)" />
      <circle cx="322" cy="146" r="94" fill="url(#hero-disc-sheen)" />
      <g fill="none" stroke="#ffffff" stroke-opacity="0.11" stroke-width="1">
        <circle cx="322" cy="146" r="84" />
        <circle cx="322" cy="146" r="74" />
        <circle cx="322" cy="146" r="64" />
        <circle cx="322" cy="146" r="54" />
        <circle cx="322" cy="146" r="44" />
      </g>
      <!-- Light reflection wedge on vinyl -->
      <path
        d="M322 146 L256 78 A94 94 0 0 1 304 54 Z"
        fill="#ffffff"
        fill-opacity="0.08"
      />
      <path
        d="M322 146 L388 214 A94 94 0 0 1 340 238 Z"
        fill="#ffffff"
        fill-opacity="0.06"
      />
      <!-- Center label -->
      <circle cx="322" cy="146" r="30" fill="var(--hero-label, #3b82f6)" />
      <circle cx="322" cy="146" r="24" fill="none" stroke="#ffffff" stroke-opacity="0.4" stroke-width="1" />
      <circle cx="322" cy="146" r="6" fill="var(--surface, #ffffff)" />
    </g>

    <!-- Record sleeve card -->
    <g transform="rotate(-7 205 144)" filter="url(#hero-shadow)">
      <rect x="108" y="46" width="194" height="194" rx="16" fill="url(#hero-sleeve-grad)" />
      <rect
        x="108"
        y="46"
        width="194"
        height="194"
        rx="16"
        fill="none"
        stroke="#ffffff"
        stroke-opacity="0.65"
        stroke-width="1.5"
      />
      <!-- Minimal abstract album art on sleeve -->
      <circle cx="205" cy="143" r="56" fill="#ffffff" fill-opacity="0.28" />
      <circle cx="205" cy="143" r="34" fill="#ffffff" fill-opacity="0.45" />
      <path
        d="M132 194 Q170 168 206 188 T278 176"
        fill="none"
        stroke="var(--hero-ink, #1e3a8a)"
        stroke-opacity="0.35"
        stroke-width="1.6"
        stroke-linecap="round"
      />
      <line
        x1="128"
        y1="72"
        x2="174"
        y2="72"
        stroke="var(--hero-ink, #1e3a8a)"
        stroke-opacity="0.45"
        stroke-width="2"
        stroke-linecap="round"
      />
      <line
        x1="128"
        y1="82"
        x2="156"
        y2="82"
        stroke="var(--hero-ink, #1e3a8a)"
        stroke-opacity="0.28"
        stroke-width="2"
        stroke-linecap="round"
      />
    </g>
  </svg>
</template>
