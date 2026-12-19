import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import data from "./data.json";

type WordTiming = { word: string; start: number; end: number };

export const ExplainerReel: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const currentTime = frame / fps;

  const sceneFiles: string[] = (data as any).sceneFiles || [];
  const words: WordTiming[] = (data as any).words || [];
  const hookBar: string = (data as any).hook_bar || (data as any).seo_title || "";

  const totalScenes = Math.max(1, sceneFiles.length);
  const framesPerScene = Math.max(1, Math.floor(durationInFrames / totalScenes));
  const sceneIndex = Math.min(totalScenes - 1, Math.floor(frame / framesPerScene));
  const sceneFrame = frame - sceneIndex * framesPerScene;

  // Smooth Ken Burns zoom & gentle pan alternation per scene
  const zoom = interpolate(sceneFrame, [0, framesPerScene], [1.0, 1.12], {
    extrapolateRight: "clamp",
  });
  const panDirection = sceneIndex % 2 === 0 ? 1 : -1;
  const panX = interpolate(
    sceneFrame,
    [0, framesPerScene],
    [-12 * panDirection, 12 * panDirection],
    { extrapolateRight: "clamp" }
  );
  const fadeIn = interpolate(sceneFrame, [0, 10], [0, 1], { extrapolateRight: "clamp" });

  // Group words into punchy 3-word caption chunks synced to audio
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
    <AbsoluteFill style={{ backgroundColor: "#000000", fontFamily: "system-ui, sans-serif" }}>
      <Audio src={staticFile("voice.mp3")} />

      {/* Center Illustrated Scene with Ken Burns Motion */}
      <div
        style={{
          position: "absolute",
          top: 220,
          bottom: 290,
          left: 0,
          right: 0,
          overflow: "hidden",
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
        }}
      >
        {sceneFiles.length > 0 && (
          <Img
            src={staticFile(sceneFiles[sceneIndex])}
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              opacity: fadeIn,
              transform: `scale(${zoom}) translateX(${panX}px)`,
            }}
          />
        )}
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
