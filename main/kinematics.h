#pragma once

#include "arm_types.h"

namespace arm{
    CartesianPosition forwardKinematics(
        const JointPositions& jointPositions,
        const ArmGeometry& geometry
    );

    bool inverseKinematics(
        const CartesianPosition& target,
        const ArmGeometry& geometry,
        const JointLimitsArray& limits,
        JointPositions& solution
    );
}