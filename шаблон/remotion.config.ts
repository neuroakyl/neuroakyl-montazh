import { Config } from "@remotion/cli/config";

// Финал 1080×1920 без «мыла»: кадры JPEG 100 % (Бобби 29.11.2026). Эти настройки читает только CLI —
// render.mjs, render2.mjs и render-kuski.mjs задают то же самое у себя.
Config.setVideoImageFormat("jpeg");
Config.setJpegQuality(100);
Config.setOverwriteOutput(true);
Config.setConcurrency(3);
