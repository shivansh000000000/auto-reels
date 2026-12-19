import React from "react";
import {
  AbsoluteFill,
  Audio,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import data from "./data.json";

type WordTiming = { word: string; start: number; end: number };
type Scene = {
  heading: string;
  badge?: string;
  subtext: string;
  accent?: string;
  svg?: string;
};

export const ExplainerReel: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const currentTime = frame / fps;

  const scenes: Scene[] = (data as any).scenes || [];
  const words: WordTiming[] = (data as any).words || [];
  const hookBar: string = (data as any).hook_bar || (data as any).seo_title || "";

  const totalScenes = Math.max(1, scenes.length);
  const framesPerScene = Math.max(1, Math.floor(durationInFrames / totalScenes));
  const sceneIndex = Math.min(totalScenes - 1, Math.floor(frame / framesPerScene));
  const sceneFrame = frame - sceneIndex * framesPerScene;
  const scene = scenes[sceneIndex] || { heading: "", subtext: "", accent: "#FACC15" };
  const accent = scene.accent || "#FACC15";

  // Smooth spring entrance, fade transitions, and continuous float/zoom
  const enter = spring({ frame: sceneFrame, fps, config: { damping: 14, stiffness: 120 } });
  const fadeIn = interpolate(sceneFrame, [0, 8], [0, 1], { extrapolateRight: "clamp" });
  const fadeOut = interpolate(
    sceneFrame,
    [Math.max(1, framesPerScene - 8), framesPerScene],
    [1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );
  const floatY = Math.sin(frame / 18) * 14;
  const gentleZoom = interpolate(sceneFrame, [0, framesPerScene], [0.96, 1.06], {
    extrapolateRight: "clamp",
  });
  const gridOffset = (frame * 1.2) % 80;
  const progress = (frame / durationInFrames) * 100;

  // Group words into 3-word chunks synced to audio
  const activeWordIdx = words.findIndex(
    (w) => currentTime >= w.start && currentTime <= w.end + 0.12
  );
  const fallbackIdx =
    activeWordIdx !== -1
      ? activeWordIdx
      : Math.max(0, words.findIndex((w) => w.start > currentTime) - 1);
  const chunkSize = 3;
  const chunkStart = Math.floor(Math.max(0, fallbackIdx) / chunkSize) * chunkSize;
  const visibleWords = words.slice(chunkStart, chunkStart + chunkSize);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#000000",
        color: "#FFFFFF",
        fontFamily: "system-ui, -apple-system, sans-serif",
        overflow: "hidden",
      }}
    >
      <Audio src={staticFile("voice.mp3")} />

      {/* Center Animated Stage */}
      <div
        style={{
          position: "absolute",
          top: 220,
          bottom: 290,
          left: 0,
          right: 0,
          overflow: "hidden",
          background: "radial-gradient(circle at 50% 42%, #182342 0%, #0B1020 72%)",
        }}
      >
        {/* Subtle moving grid backdrop */}
        <div
          style={{
            position: "absolute",
            inset: -80,
            backgroundImage:
              "linear-gradient(rgba(255,255,255,0.04) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.04) 1px, transparent 1px)",
            backgroundSize: "80px 80px",
            transform: `translateY(${gridOffset}px)`,
          }}
        />

        {/* Ambient glow orb */}
        <div
          style={{
            position: "absolute",
            top: "14%",
            left: "50%",
            width: 620,
            height: 620,
            transform: "translateX(-50%)",
            borderRadius: "50%",
            background: `radial-gradient(circle, ${accent}30 0%, transparent 68%)`,
            filter: "blur(24px)",
          }}
        />

        {/* Thin progress bar inside top of stage */}
        <div
          style={{
            position: "absolute",
            top: 0,
            left: 0,
            right: 0,
            height: 8,
            backgroundColor: "rgba(255,255,255,0.12)",
          }}
        >
          <div
            style={{
              width: `${progress}%`,
              height: "100%",
              backgroundColor: accent,
              boxShadow: `0 0 14px ${accent}`,
            }}
          />
        </div>

        {/* Animated SVG Scene Content */}
        <div
          style={{
            position: "absolute",
            inset: 50,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            opacity: fadeIn * fadeOut,
            transform: `translateY(${(1 - enter) * 36}px) scale(${gentleZoom})`,
            textAlign: "center",
          }}
        >
          {scene.badge && (
            <div
              style={{
                padding: "8px 24px",
                borderRadius: 999,
                border: `2px solid ${accent}`,
                backgroundColor: `${accent}22`,
                color: accent,
                fontSize: 26,
                fontWeight: 800,
                letterSpacing: 3,
                marginBottom: 24,
                textTransform: "uppercase",
              }}
            >
              {scene.badge}
            </div>
          )}

          {scene.svg && (
            <div
              style={{
                width: 460,
                height: 460,
                transform: `translateY(${floatY}px)`,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                marginBottom: 28,
                filter: `drop-shadow(0 18px 32px ${accent}40)`,
              }}
              dangerouslySetInnerHTML={{
                __html: scene.svg.replace(
                  "<svg ",
                  '<svg width="460" height="460" '
                ),
              }}
            />
          )}

          <div
            style={{
              fontSize: 66,
              fontWeight: 900,
              lineHeight: 1.1,
              color: "#FFFFFF",
              marginBottom: 16,
              textShadow: "0 6px 22px rgba(0,0,0,0.55)",
            }}
          >
            {scene.heading}
          </div>

          <div
            style={{
              fontSize: 36,
              fontWeight: 500,
              color: "rgba(255,255,255,0.85)",
              lineHeight: 1.3,
              maxWidth: 820,
            }}
          >
            {scene.subtext}
          </div>
        </div>
      </div>

      {/* Fixed Top Black Hook Bar */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 220,
          backgroundColor: "#000000",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          padding: "40px 50px 10px 50px",
          textAlign: "center",
        }}
      >
        <div
          style={{
            color: "#FFFFFF",
            fontSize: 54,
            fontWeight: 800,
            lineHeight: 1.2,
          }}
        >
          {hookBar}
        </div>
      </div>

      {/* Bottom Black Caption Bar (Bold White + Yellow Highlight) */}
      <div
        style={{
          position: "absolute",
          bottom: 0,
          left: 0,
          right: 0,
          height: 290,
          backgroundColor: "#000000",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          padding: "10px 50px 40px 50px",
          flexWrap: "wrap",
          gap: 18,
          textAlign: "center",
        }}
      >
        {visibleWords.map((w, i) => {
          const globalIdx = chunkStart + i;
          const isActive = globalIdx === fallbackIdx;
          return (
            <span
              key={`${globalIdx}-${w.word}`}
              style={{
                fontSize: 64,
                fontWeight: 900,
                textTransform: "uppercase",
                color: isActive ? "#FACC15" : "#FFFFFF",
                letterSpacing: 1,
              }}
            >
              {w.word}
            </span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
