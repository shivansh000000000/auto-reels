import React from "react";
import { Composition } from "remotion";
import { ExplainerReel } from "./ExplainerReel";
import reelData from "../public/reel_data.json";

const FPS = (reelData as { fps?: number }).fps ?? 30;
const DURATION_IN_FRAMES =
  (reelData as { duration_in_frames?: number }).duration_in_frames ?? 900;

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="ExplainerReel"
      component={ExplainerReel}
      durationInFrames={DURATION_IN_FRAMES}
      fps={FPS}
      width={1080}
      height={1920}
    />
  );
};
