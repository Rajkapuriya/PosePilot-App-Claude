import { View } from 'react-native';

import { peopleOf, segmentsFor } from '@/features/studio/poseGeometry';
import { useTheme } from '@/theme';

/** Stick-figure preview of a pose's target keypoints (decorative; text describes the pose). */
export function PoseFigure({ keypoints, width, height }: { keypoints: unknown; width: number; height: number }) {
  const { colors, radii } = useTheme();
  const thickness = Math.max(2, Math.round(width / 45));
  const r = thickness * 2.5;
  return (
    <View
      importantForAccessibility="no-hide-descendants"
      accessibilityElementsHidden
      style={{ width, height, borderRadius: radii.md, backgroundColor: colors.bgElevated, overflow: 'hidden' }}
    >
      {peopleOf(keypoints).flatMap((person, p) => [
        ...segmentsFor(person, width, height, thickness).map((s, i) => (
          <View
            key={`${p}-${i}`}
            style={{
              position: 'absolute',
              left: s.left,
              top: s.top,
              width: s.length,
              height: thickness,
              borderRadius: thickness,
              backgroundColor: colors.accentSecondary,
              transform: [{ rotate: `${s.angleDeg}deg` }],
            }}
          />
        )),
        <View
          key={`${p}-head`}
          style={{
            position: 'absolute',
            left: person[0][0] * width - r,
            top: person[0][1] * height - r,
            width: r * 2,
            height: r * 2,
            borderRadius: r,
            borderWidth: thickness,
            borderColor: colors.textPrimary,
          }}
        />,
      ])}
    </View>
  );
}
