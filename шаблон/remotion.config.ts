import { Config } from "@remotion/cli/config";

// Качество (Бобби 28.11.2026: «мыло» в роликах): кадры JPEG 100 % вместо 80 по умолчанию,
// рендер в 4K — композиция 1080×1920 × scale 2 = 2160×3840. Аватар 2K и Б-роллы 4K так сохраняют детали.
Config.setVideoImageFormat("jpeg");
Config.setJpegQuality(100);
Config.setScale(2);
Config.setOverwriteOutput(true);
Config.setConcurrency(2); // 4K на 16 ГБ: больше двух вкладок — своп
