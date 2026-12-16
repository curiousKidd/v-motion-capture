using UnityEngine;

public sealed class HumanoidRetargeter : MonoBehaviour
{
    [SerializeField] Animator animator;
    [SerializeField] MotionReceiver receiver;
    readonly RetargeterCore retargeter = new RetargeterCore();

    void OnAnimatorIK(int layerIndex)
    {
        if (receiver == null) return;
        MotionPacket packet = receiver.TakeLatest();
        if (packet == null) return;
        Apply(ArmSide.Left, packet.body["leftShoulder"], packet.body["leftElbow"], packet.body["leftWrist"]);
        Apply(ArmSide.Right, packet.body["rightShoulder"], packet.body["rightElbow"], packet.body["rightWrist"]);
    }

    void Apply(ArmSide side, Joint shoulder, Joint elbow, Joint wrist)
    {
        ArmRotations rotations = retargeter.Retarget(side, ToVec3(shoulder), shoulder.c, ToVec3(elbow), elbow.c, ToVec3(wrist), wrist.c);
        if (side == ArmSide.Left)
        {
            animator.SetBoneLocalRotation(HumanBodyBones.LeftUpperArm, ToUnity(rotations.upper));
            animator.SetBoneLocalRotation(HumanBodyBones.LeftLowerArm, ToUnity(rotations.lower));
        }
        else
        {
            animator.SetBoneLocalRotation(HumanBodyBones.RightUpperArm, ToUnity(rotations.upper));
            animator.SetBoneLocalRotation(HumanBodyBones.RightLowerArm, ToUnity(rotations.lower));
        }
    }

    static Vec3 ToVec3(Joint joint) { return new Vec3(joint.p[0], joint.p[1], joint.p[2]); }
    static Quaternion ToUnity(Quat q) { return new Quaternion(q.x, q.y, q.z, q.w); }
}
