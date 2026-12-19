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

export const ExplainerReel: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const scenes = data.scenes || [];
  const framesPerScene = Math.max(1, Math.floor(durationInFrames / scenes.length));
  const sceneIndex = Math.min(scenes.length - 1, Math.floor(frame / framesPerScene));
  const sceneFrame = frame - sceneIndex * framesPerScene;
  const scene = scenes[sceneIndex];

  const pop = spring({ frame: sceneFrame, fps, config: { damping: 14 } });
  const fade = interpolate(sceneFrame, [0, 8], [0, 1], { extrapolateRight: "clamp" });
  const progress = (frame / durationInFrames) * 100;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: scene.bg || "#0B1020",
        color: "#FFFFFF",
        fontFamily: "system-ui, sans-serif",
        justifyContent: "center",
        alignItems: "center",
        padding: 80,
      }}
    >
      <Audio src={staticFile("voice.mp3")} />

      <div
        style={{
          position: "absolute",
          top: 60,
          left: 60,
          right: 60,
          height: 10,
          backgroundColor: "rgba(255,255,255,0.18)",
          borderRadius: 10,
        }}
      >
        <div
          style={{
            width: `${progress}%`,
            height: "100%",
            backgroundColor: scene.accent || "#38BDF8",
            borderRadius: 10,
          }}
        />
      </div>

      <div
        style={{
          opacity: fade,
          transform: `scale(${0.85 + 0.15 * pop})`,
          textAlign: "center",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 36,
        }}
      >
        <div style={{ fontSize: 180 }}>{scene.emoji}</div>
        <div
          style={{
            fontSize: 78,
            fontWeight: 800,
            lineHeight: 1.1,
            color: scene.accent || "#38BDF8",
          }}
        >
          {scene.heading}
        </div>
        <div style={{ fontSize: 48, fontWeight: 500, opacity: 0.92, lineHeight: 1.3 }}>
          {scene.subtext}
        </div>
      </div>

      <div
        style={{
          position: "absolute",
          bottom: 100,
          fontSize: 30,
          opacity: 0.65,
          letterSpacing: 1,
        }}
      >
        {data.seo_title}
      </div>
    </AbsoluteFill>
  );
};
