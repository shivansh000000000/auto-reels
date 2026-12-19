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
type SceneItem = { file: string; motion: string };

export const ExplainerReel: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const currentTime = frame / fps;

  const scenes: SceneItem[] = (data as any).scenes || [];
  const bgmFile: string = (data as any).bgmFile || "";
  const hookBar: string = (data as any).hookBar || "";
  const words: WordTiming[] = (data as any).words || [];

  const totalScenes = Math.max(scenes.length, 1);
  const framesPerScene = durationInFrames / totalScenes;
  const activeIdx = Math.min(Math.floor(frame / framesPerScene), totalScenes - 1);
  const sceneFrame = frame - activeIdx * framesPerScene;
  const progress = Math.min(Math.max(sceneFrame / framesPerScene, 0), 1);

  const currentScene = scenes[activeIdx];
  const motion = currentScene?.motion || "zoom_in";

  // Story-driven animation choreography
  let scale = 1.08;
  let translateX = 0;
  let translateY = 0;

  switch (motion) {
    case "zoom_in":
      scale = interpolate(progress, [0, 1], [1.02, 1.18]);
      break;
    case "zoom_out":
      scale = interpolate(progress, [0, 1], [1.18, 1.02]);
      break;
    case "pan_left":
      scale = 1.16;
      translateX = interpolate(progress, [0, 1], [45, -45]);
      break;
    case "pan_right":
      scale = 1.16;
      translateX = interpolate(progress, [0, 1], [-45, 45]);
      break;
    case "tilt_up":
      scale = 1.16;
      translateY = interpolate(progress, [0, 1], [45, -45]);
      break;
    case "dramatic_shake": {
      scale = interpolate(progress, [0, 0.25, 1], [1.05, 1.15, 1.18]);
      const decay = Math.max(0, 1 - sceneFrame / (fps * 0.6));
      translateX = Math.sin(sceneFrame * 1.8) * 14 * decay;
      translateY = Math.cos(sceneFrame * 1.5) * 8 * decay;
      break;
    }
    case "slow_drift":
    default:
      scale = interpolate(progress, [0, 1], [1.06, 1.12]);
      translateX = Math.sin(progress * Math.PI) * 18;
      translateY = Math.cos(progress * Math.PI) * 10;
      break;
  }

  // Smooth fade-in and fade-out on each cut
  const fadeIn = interpolate(sceneFrame, [0, 8], [0, 1], { extrapolateRight: "clamp" });
  const fadeOut = interpolate(
    sceneFrame,
    [framesPerScene - 8, framesPerScene],
    [1, 0.35],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );
  const opacity = Math.min(fadeIn, fadeOut);

  // Karaoke 3-word caption chunks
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

      {/* Center Stage: Animated Story Scenes */}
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
        {currentScene && (
          <Img
            src={staticFile(currentScene.file)}
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              objectPosition: "center center",
              transform: `scale(${scale}) translate(${translateX}px, ${translateY}px)`,
              opacity,
            }}
          />
        )}

        {/* Subtle cinematic vignette */}
        <div
          style={{
            position: "absolute",
            inset: 0,
            background:
              "radial-gradient(circle, rgba(0,0,0,0) 58%, rgba(0,0,0,0.45) 100%)",
            pointerEvents: "none",
          }}
        />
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
