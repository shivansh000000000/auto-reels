import { Composition } from "remotion";
import { ExplainerReel } from "./ExplainerReel";
import data from "./data.json";

const FPS = 30;
const durationInFrames = Math.max(90, Math.ceil((data.durationSeconds || 30) * FPS));

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="ExplainerReel"
      component={ExplainerReel}
      durationInFrames={durationInFrames}
      fps={FPS}
      width={1080}
      height={1920}
    />
  );
};
