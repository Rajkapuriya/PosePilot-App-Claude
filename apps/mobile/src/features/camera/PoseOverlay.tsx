import { memo } from 'react';
import { StyleSheet, View } from 'react-native';

import { COCO_EDGES, segmentsFor, type Keypoint } from '@/features/studio/poseGeometry';

import { visible, type Pose } from './pose';

function Skeleton({ pose, width, height, color, thickness, opacity }: {
  pose: Pose;
  width: number;
  height: number;
  color: string;
  thickness: number;
  opacity: number;
}) {
  const points = pose.map((j): Keypoint => [j.x, j.y]);
  return segmentsFor(points, width, height, thickness).map((s, i) => {
    const [a, b] = COCO_EDGES[i];
    if (!visible(pose[a]) || !visible(pose[b])) return null;
    return (
      <View
        key={i}
        style={{
          position: 'absolute',
          left: s.left,
          top: s.top,
          width: s.length,
          height: thickness,
          borderRadius: thickness,
          backgroundColor: color,
          opacity,
          transform: [{ rotate: `${s.angleDeg}deg` }],
        }}
      />
    );
  });
}

/** Target (thick, translucent) and live skeleton. Decorative: the guidance text carries meaning. */
export const PoseOverlay = memo(function PoseOverlay(props: {
  target: Pose | null;
  live: Pose | null;
  width: number;
  height: number;
  flip: boolean;
  good: boolean;
  showGrid: boolean;
}) {
  const { target, live, width, height, flip, good, showGrid } = props;
  return (
    <View
      pointerEvents="none"
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants"
      style={[StyleSheet.absoluteFill, flip ? { transform: [{ scaleX: -1 }] } : null]}
    >
      {showGrid
        ? [1 / 3, 2 / 3].flatMap((f) => [
            <View key={`v${f}`} style={[styles.line, { left: width * f, top: 0, bottom: 0, width: 1 }]} />,
            <View key={`h${f}`} style={[styles.line, { top: height * f, left: 0, right: 0, height: 1 }]} />,
          ])
        : null}
      {target ? (
        <Skeleton pose={target} width={width} height={height} color="#A78BFA" thickness={14} opacity={0.45} />
      ) : null}
      {live ? (
        <Skeleton
          pose={live}
          width={width}
          height={height}
          color={good ? '#22C55E' : '#FFFFFF'}
          thickness={4}
          opacity={0.95}
        />
      ) : null}
    </View>
  );
});

const styles = StyleSheet.create({ line: { position: 'absolute', backgroundColor: 'rgba(255,255,255,0.35)' } });
