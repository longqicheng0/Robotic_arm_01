#include "kinematics.h"
#include <cmath>
#include <cstddef>
#include <algorithm>
#ifdef ESP_PLATFORM
#include "esp_log.h"
#else
#include <cstdio>
#endif

namespace arm{
    constexpr float kPi = 3.14159265358979323846f;
    
    static float degreesToRadians(float degrees){
        return degrees * kPi / 180.0f;
    }

    static float radiansToDegrees(float radians){
        return radians * 180.0f / kPi;
    }

    CartesianPosition forwardKinematics(const JointPositions& jointPositions, const ArmGeometry& geometry)
    {
        //for FK, we will use a simple 3d rotation matrix model to calculate the position of the tool.

        //we would have BPE = BRS*SPE + BtS
        //we would have BPT = BRE*EPT + BtE
        //we would have WPT = WRB*BPT
        //with variables: Theta_Base, Theta_Shoulder, Theta_Elbow, Xse, Zse, Zbs, Lt

        float thetaBaseRad = degreesToRadians(jointPositions.jointDegrees[static_cast<std::size_t>(JointId::Base)]);
        float thetaShoulderRad = degreesToRadians(jointPositions.jointDegrees[static_cast<std::size_t>(JointId::Shoulder)]);
        float thetaElbowRad = degreesToRadians(jointPositions.jointDegrees[static_cast<std::size_t>(JointId::Elbow)]);

        float Xse = geometry.shoulderToElbowXMeters;
        float Zse = geometry.shoulderToElbowZMeters;
        float Zbs = geometry.baseHeightMeters;
        float Lt = geometry.elbowToToolMeters;

        //normally we would write out entire matrix stated in line 17-19
        //but here we expand those by hand down on paper so we save some hassle.

        //by expanding we can obtain radiusMeters is the tool's dist from the bases vertical roation axis
        float radiusMeters = 
            Xse * std::cos(thetaShoulderRad) 
            + Zse * std::sin(thetaShoulderRad) 
            + Lt * std::sin(thetaShoulderRad + thetaElbowRad);

        //z of the toolls can be calculated directly
        float toolZMeters =
            Zbs
            - Xse * std::sin(thetaShoulderRad)
            + Zse * std::cos(thetaShoulderRad)
            + Lt * std::cos(thetaShoulderRad + thetaElbowRad);
        
        //after applying base rotation, we have the final x and y of the tool
        float toolXMeters = radiusMeters * std::cos(thetaBaseRad);
        float toolYMeters = radiusMeters * std::sin(thetaBaseRad);

        return CartesianPosition{
            toolXMeters,
            toolYMeters,
            toolZMeters
        };
    }

    bool inverseKinematics(
        const CartesianPosition& target,
        const ArmGeometry& geometry,
        const JointLimitsArray,
        JointPositions& solution
    ){
        //this is the analytical IK meaning its based on geometry, not solved numerically.

        float Xse = geometry.shoulderToElbowXMeters;
        float Zse = geometry.shoulderToElbowZMeters;
        float Zbs = geometry.baseHeightMeters;
        float Lt = geometry.elbowToToolMeters;

         if ((!std::isfinite(target.xMeters)) || (!std::isfinite(target.yMeters)) || (!std::isfinite(target.zMeters))){
            #ifdef ESP_PLATFORM
                        ESP_LOGE("kinematics", "IK invalid input");
            #else
                        std::fprintf(stderr, "IK invalid input\n");
            #endif
            return false; // Invalid input
        }

        float thetaBaseRad = std::atan2(target.yMeters, target.xMeters);
        float radiusMeters = std::hypot(target.xMeters, target.yMeters);
        float heightMeters = target.zMeters - Zbs;

       

        float upperArmLength = std::hypot(Xse, Zse);//L1
        float foreArmLength = Lt;//L2
        float distanceMeters = std::hypot(radiusMeters, heightMeters);//d

        //quick check if IK is unreachable
        if ((std::abs(distanceMeters) > (upperArmLength + foreArmLength)) || (std::abs(distanceMeters) < std::abs(upperArmLength - foreArmLength))) {
            #ifdef ESP_PLATFORM
                        ESP_LOGE("kinematics", "IK unreachable");
            #else
                        std::fprintf(stderr, "IK unreachable\n");
            #endif
            return false; // Target is unreachable
        }

        //offset due to 30mm physical offset, correct it to get ThetaElbow
        float alphaRad = std::acos(std::clamp((upperArmLength * upperArmLength + foreArmLength * foreArmLength - distanceMeters * distanceMeters) / (2 * upperArmLength * foreArmLength), -1.0f, 1.0f));
        float offsetRad = std::atan2(Xse, Zse);
        float ThetaElbowRad = kPi - (alphaRad - offsetRad);


        float tiltRad = std::atan2(radiusMeters, heightMeters);
        float betaRad = std::acos(std::clamp((upperArmLength * upperArmLength + distanceMeters * distanceMeters - foreArmLength * foreArmLength) / (2 * upperArmLength * distanceMeters), -1.0f, 1.0f));
        float ThetaShoulderRad = tiltRad - betaRad - offsetRad;

        //convert to degrees
        float thetaBaseDeg = radiansToDegrees(thetaBaseRad);
        float thetaShoulderDeg = radiansToDegrees(ThetaShoulderRad);
        float thetaElbowDeg = radiansToDegrees(ThetaElbowRad);

        solution.jointDegrees[static_cast<std::size_t>(JointId::Base)] = thetaBaseDeg;
        solution.jointDegrees[static_cast<std::size_t>(JointId::Shoulder)] = thetaShoulderDeg;
        solution.jointDegrees[static_cast<std::size_t>(JointId::Elbow)] = thetaElbowDeg;

        return true;

    }

}
