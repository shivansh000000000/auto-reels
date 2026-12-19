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
import reelData from "../public/reel_data.json";

type Scene = {
  file?: string;
  image?: string;
  caption?: string;
  motion?: string;
};

type ReelData = {
  title?: string;
  audio?: string;
  scenes?: Scene[];
};

const data = reelData as ReelData;

const getMotionStyle = (
  motion: string | undefined,
  progress: number
): React.CSSProperties => {
  switch (motion) {
    case "zoom_in":
      return {
        transform: `scale(${interpolate(progress, [0, 1], [1.0, 1.15])})`,
      };
    case "zoom_out":
      return {
        transform: `scale(${interpolate(progress, [0, 1], [1.15, 1.0])})`,
      };
    case "pan_left":
      return {
        transform: `scale(1.12) translateX(${interpolate(progress, [0, 1], [3, -3])}%)`,
      };
    case "pan_right":
      return {
        transform: `scale(1.12) translateX(${interpolate(progress, [0, 1], [-3, 3])}%)`,
      };
    case "tilt_up":
      return {
        transform: `scale(1.12) translateY(${interpolate(progress, [0, 1], [3, -3])}%)`,
      };
    case "dramatic_shake": {
      const shake = Math.sin(progress * Math.PI * 10) * 1.2;
      return {
        transform: `scale(1.1) translate(${shake}%, ${shake * 0.5}%)`,
      };
    }
    case "slow_drift":
    default:
      return {
        transform: `scale(${interpolate(progress, [0, 1], [1.02, 1.1])}) translateY(${interpolate(progress, [0, 1], [1, -1])}%)`,
      };
  }
};

export const ExplainerReel: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  const scenes = data.scenes ?? [];
  const totalScenes = Math.max(scenes.length, 1);
  const framesPerScene = Math.max(Math.floor(durationInFrames / totalScenes), 1);

  const sceneIndex = Math.min(
    Math.floor(frame / framesPerScene),
    totalScenes - 1
  );
  const currentScene = scenes[sceneIndex];
  const sceneFrame = frame - sceneIndex * framesPerScene;
  const progress = Math.min(Math.max(sceneFrame / framesPerScene, 0), 1);

  // Supports both "file" and "image" keys so staticFile never gets undefined
  const scenePath = currentScene?.file ?? currentScene?.image;
  const audioPath = data.audio ?? "voiceover.wav";

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#1F2A5A",
        justifyContent: "center",
        alignItems: "center",
        overflow: "hidden",
        fontFamily: "sans-serif",
      }}
    >
      {audioPath && <Audio src={staticFile(audioPath)} />}

      {scenePath && (
        <Img
          src={staticFile(scenePath)}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            ...getMotionStyle(currentScene?.motion, progress),
          }}
        />
      )}

      {/* Subtle bottom gradient for caption readability */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(to top, rgba(31, 42, 90, 0.85) 0%, rgba(31, 42, 90, 0.0) 45%)",
        }}
      />

      {/* Top brand badge */}
      <div
        style={{
          position: "absolute",
          top: 60,
          left: 0,
          right: 0,
          display: "flex",
          justifyContent: "center",
        }}
      >
        <div
          style={{
            backgroundColor: "rgba(31, 42, 90, 0.78)",
            border: "2px solid #F6C445",
            color: "#F6C445",
            padding: "10px 26px",
            borderRadius: 999,
            fontSize: 28,
            fontWeight: 700,
            letterSpacing: 1,
          }}
        >
          @kikokikahani
        </div>
      </div>

      {/* Burned-in Hinglish subtitle */}
      {currentScene?.caption && (
        <div
          style={{
            position: "absolute",
            bottom: 180,
            left: 60,
            right: 60,
            textAlign: "center",
          }}
        >
          <span
            style={{
              display: "inline-block",
              backgroundColor: "rgba(18, 24, 52, 0.75)",
              color: "#FFFFFF",
              padding: "16px 28px",
              borderRadius: 20,
              fontSize: 48,
              fontWeight: 800,
              lineHeight: 1.25,
              borderBottom: "4px solid #FF5E5B",
            }}
          >
            {currentScene.caption}
          </span>
        </div>
      )}
    </AbsoluteFill>
  );
};
