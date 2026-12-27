#!/usr/bin/env node
'use strict';

const fs = require('node:fs');
const path = require('node:path');
const {defaults, measure, replay, samples} = require('../src/waytoagi_gesture/practice/model.js');

const output = path.resolve(__dirname, '..', 'docs', 'demos', 'practice.svg');
const frames = replay(samples('loops'), defaults);
const index = 144;
const finger = frames[index].finger;
const cursor = frames[index].cursor;
const line = (key, count) => frames.slice(0, count).map(
  frame => frame[key].map(coord => coord.toFixed(1)).join(',')
).join(' ');
const probes = measure(defaults);
const label = value => value.toFixed(1);
const template = `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="600" viewBox="0 0 1200 600" role="img" aria-labelledby="title desc">
  <title id="title">手势练习台 · 画个 8</title>
  <desc id="desc">橙色虚线是指尖位置，绿色实线是根据默认参数计算的光标轨迹。右侧展示跟随速度、抖动和到达目标的帧数。</desc>
  <defs>
    <pattern id="grid" width="35" height="35" patternUnits="userSpaceOnUse" x="18" y="8">
      <circle cx="2" cy="2" r="1.5" fill="#375653"/>
    </pattern>
  </defs>
  <g font-family="system-ui, PingFang SC, Microsoft YaHei, sans-serif">
    <rect width="1200" height="600" fill="#eff4f1" rx="22"/>
    <text x="42" y="65" font-size="32" font-weight="700" fill="#123932">手势练习台</text>
    <text x="227" y="62" font-size="21" fill="#506b62">画个 8</text>
    <text x="1152" y="62" text-anchor="end" font-size="22" font-weight="650" fill="#116757">WayToAGI</text>
    <rect x="36" y="100" width="765" height="457" rx="18" fill="#102927"/>
    <rect x="42" y="112" width="750" height="430" fill="url(#grid)"/>
    <g transform="translate(38,142) scale(.59 .53)">
      <ellipse cx="640" cy="360" rx="64" ry="36" fill="#224540" stroke="#6a8d89" stroke-width="2.5" stroke-dasharray="6 7"/>
      <g fill="none" stroke-linecap="round" stroke-linejoin="round">
        <polyline points="`+line('finger', frames.length)+`" stroke="#567f77" stroke-width="4" stroke-dasharray="6 13"/>
        <polyline points="`+line('finger', index + 1)+`" stroke="#ffa965" stroke-width="6" stroke-dasharray="11 12"/>
        <polyline points="`+line('cursor', index + 1)+`" stroke="#73f0cd" stroke-width="8"/>
      </g>
      <circle cx="`+label(finger[0])+`" cy="`+label(finger[1])+`" r="15" fill="#ffa965" stroke="#102927" stroke-width="3"/>
      <g transform="translate(`+cursor.join(' ')+`)">
        <circle r="32" fill="#73f0cd" opacity=".2"/>
        <path d="M0 0L12 38L18 23L36 19Z" fill="#d5fff4" stroke="#155b4c" stroke-width="3.5" stroke-linejoin="round"/>
      </g>
    </g>
    <g font-size="19" fill="#d8efea">
      <path d="M68 137h30" stroke="#ffa965" stroke-width="3" stroke-dasharray="8 4"/>
      <text x="108" y="144">指尖</text>
      <path d="M180 137h30" stroke="#73f0cd" stroke-width="4"/>
      <text x="220" y="144">光标</text>
      <text x="68" y="528">`+(index/30).toFixed(1)+` / 6.0 秒</text>
      <text x="768" y="528" text-anchor="end">30 帧 / 秒</text>
    </g>
    <rect x="825" y="100" width="337" height="457" rx="18" fill="white"/>
    <g fill="#163932" font-size="23" font-weight="650">
      <text x="858" y="155">跟随速度</text>
      <text x="1129" y="155" text-anchor="end">`+defaults.smoothing+`</text>
      <path d="M861 190H1126" stroke="#dde9e5" stroke-width="8" stroke-linecap="round"/>
      <path d="M861 190H927" stroke="#087762" stroke-width="8" stroke-linecap="round"/>
      <circle cx="927" cy="190" r="11" fill="#087762"/>
    </g>
    <g font-size="19" fill="#506b62">
      <text x="858" y="240">停住时的抖动</text>
      <text x="858" y="350">跟上目标</text>
      <text x="858" y="458">向右能到</text>
    </g>
    <g fill="#163932" font-size="33" font-weight="650">
      <text x="858" y="287">`+label(probes.scatter)+` 像素</text>
      <text x="858" y="397">`+probes.frames+` 帧</text>
      <text x="858" y="505">`+label(probes.reach*100)+`%</text>
    </g>
  </g>
</svg>
`;

if (process.argv.includes('--check')) {
  if (!fs.existsSync(output) || fs.readFileSync(output, 'utf8').replaceAll('\r\n', '\n') !== template) {
    throw Error('Run node scripts/preview.cjs to rebuild docs/demos/practice.svg');
  }
  console.log('OK: preview matches the default profile');
} else {
  fs.mkdirSync(path.dirname(output), {recursive: true});
  fs.writeFileSync(output, template);
}
