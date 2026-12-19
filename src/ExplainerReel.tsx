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
  const bgmFile: string = (data as any).bgmFile || "";
  const hookBar: string = (data as any).hookBar || "";
  const words: WordTiming[] = (data as any).words || [];

  const totalScenes = Math.max(sceneFiles.length, 1);
  const framesPerScene = durationInFrames / totalScenes;
  const activeSceneIndex = Math.min(
    Math.floor(frame / framesPerScene),
    totalScenes - 1
  );
  const sceneFrame = frame - activeSceneIndex * framesPerScene;

  // Smooth alternating Ken Burns motion
  const zoomStart = activeSceneIndex % 2 === 0 ? 1.12 : 1.2;
  const zoomEnd = activeSceneIndex % 2 === 0 ? 1.2 : 1.12;
  const scale = interpolate(sceneFrame, [0, framesPerScene], [zoomStart, zoomEnd], {
    extrapolateRight: "clamp",
  });
  const fadeOpacity = interpolate(sceneFrame, [0, 8], [0.25, 1], {
    extrapolateRight: "clamp",
  });

  // Group words into 3-word karaoke chunks
  const activeWordIdx = words.findIndex(
    (w) => currentTime >= w.start && currentTime <= w.end + 0.12
  );
  const fallbackIdx =
    activeWordIdx >= 0
      ? activeWordIdx
      : Math.max(
          0,
          words.findLastIndex((w) => currentTime >= w.start)
        );
  const chunkStart = Math.floor(fallbackIdx / 3) * 3;
  const visibleWords = words.slice(chunkStart, chunkStart + 3);

  return (
    <AbsoluteFill style={{ backgroundColor: "#000000", fontFamily: "sans-serif" }}>
      {/* Audio */}
      <Audio src={staticFile("voice.mp3")} volume={1} />
      {bgmFile && <Audio src={staticFile(bgmFile)} volume={0.14} />}

      {/* Center Stage: 12 Kiko Scenes */}
      <div
        style={{
          position: "absolute",
          top: 220,
          left: 0,
          width: 1080,
          height: 1410,
          overflow: "hidden",
          backgroundColor: "#0f172a",
        }}
      >
        {sceneFiles[activeSceneIndex] && (
          <Img
            src={staticFile(sceneFiles[activeSceneIndex])}
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              objectPosition: "left center",
              transform: `scale(${scale})`,
              transformOrigin: "left center",
              opacity: fadeOpacity,
            }}
          />
        )}
      </div>

      {/* Top Black Hook Bar */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          width: 1080,
          height: 220,
          backgroundColor: "#000000",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          padding: "0 48px",
          textAlign: "center",
        }}
      >
        <div
          style={{
            color: "#FFFFFF",
            fontSize: 54,
            fontWeight: 800,
            lineHeight: 1.15,
          }}
        >
          {hookBar}
        </div>
      </div>

      {/* Bottom Black Karaoke Caption Bar */}
      <div
        style={{
          position: "absolute",
          bottom: 0,
          left: 0,
          width: 1080,
          height: 290,
          backgroundColor: "#000000",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          padding: "0 40px",
          textAlign: "center",
        }}
      >
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            justifyContent: "center",
            gap: "18px",
          }}
        >
          {visibleWords.map((w, i) => {
            const globalIdx = chunkStart + i;
            const isActive = globalIdx === fallbackIdx;
            return (
              <span
                key={`${globalIdx}-${w.word}`}
                style={{
                  color: isActive ? "#FACC15" : "#FFFFFF",
                  fontSize: 64,
                  fontWeight: 900,
                  textTransform: "uppercase",
                  letterSpacing: "1px",
                }}
              >
                {w.word}
              </span>
            );
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};
