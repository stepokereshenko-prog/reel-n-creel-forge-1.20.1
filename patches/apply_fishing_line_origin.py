from pathlib import Path
import json

root = Path(".")
mixin = root / "src/main/java/io/github/esclovrrivulet/creel/mixin/FishingHookRendererMixin.java"
mixin.parent.mkdir(parents=True, exist_ok=True)
source = r"""
package io.github.esclovrrivulet.creel.mixin;

import com.llamalad7.mixinextras.injector.ModifyExpressionValue;
import com.llamalad7.mixinextras.sugar.Local;
import io.github.esclovrrivulet.creel.client.RodLine;
import io.github.esclovrrivulet.creel.client.RodPose;
import io.github.esclovrrivulet.creel.client.StickRodTable;
import io.github.esclovrrivulet.creel.fishing.RodTable;
import net.minecraft.client.renderer.entity.FishingHookRenderer;
import net.minecraft.world.entity.HumanoidArm;
import net.minecraft.world.entity.Pose;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.entity.projectile.FishingHook;
import net.minecraft.world.phys.Vec3;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyVariable;

@Mixin(FishingHookRenderer.class)
public abstract class FishingHookRendererMixin {
    @ModifyExpressionValue(
        method = "render(Lnet/minecraft/world/entity/projectile/FishingHook;FFLcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/MultiBufferSource;I)V",
        at = @At(value = "INVOKE", target = "Lnet/minecraft/world/phys/Vec3;xRot(F)Lnet/minecraft/world/phys/Vec3;"),
        allow = 1
    )
    private Vec3 creel$correctFirstPersonOrigin(
        Vec3 handOffset,
        @Local(argsOnly = true, ordinal = 1) float partialTicks,
        @Local(ordinal = 0) Player owner
    ) {
        if (owner == null) return handOffset;
        Vec3 feet = owner.getPosition(partialTicks);
        Vec3 vanillaWorld = feet.add(handOffset).add(0.0D, owner.getEyeHeight(Pose.STANDING), 0.0D);
        Vec3 corrected = RodLine.start(owner, 0.0F, partialTicks, vanillaWorld);
        return corrected.subtract(feet).subtract(0.0D, owner.getEyeHeight(Pose.STANDING), 0.0D);
    }

    private static float creel$thirdPersonComponent(Player owner, FishingHook hook, float partialTicks, float vanilla, int axis) {
        if (owner == null) return vanilla;
        RodTable.Rod rod = RodLine.lineRod(owner);
        if (rod == null) return vanilla;
        HumanoidArm arm = rod == StickRodTable.FISHING_ROD ? RodLine.vanillaArm(owner) : RodLine.holdingArm(owner);
        Vec3 tip = RodPose.tip(owner, rod, arm, false, partialTicks);
        if (tip == null) return vanilla;
        Vec3 relative = tip.subtract(hook.getPosition(partialTicks));
        return (float)(axis == 0 ? relative.x : axis == 1 ? relative.y : relative.z);
    }

    @ModifyVariable(method = "render(Lnet/minecraft/world/entity/projectile/FishingHook;FFLcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/MultiBufferSource;I)V", at = @At("STORE"), ordinal = 6, require = 0)
    private float creel$thirdPersonLineX(float x, @Local(argsOnly = true) FishingHook hook, @Local(argsOnly = true, ordinal = 1) float partialTicks, @Local(ordinal = 0) Player owner) {
        return creel$thirdPersonComponent(owner, hook, partialTicks, x, 0);
    }
    @ModifyVariable(method = "render(Lnet/minecraft/world/entity/projectile/FishingHook;FFLcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/MultiBufferSource;I)V", at = @At("STORE"), ordinal = 7, require = 0)
    private float creel$thirdPersonLineY(float y, @Local(argsOnly = true) FishingHook hook, @Local(argsOnly = true, ordinal = 1) float partialTicks, @Local(ordinal = 0) Player owner) {
        return creel$thirdPersonComponent(owner, hook, partialTicks, y, 1);
    }
    @ModifyVariable(method = "render(Lnet/minecraft/world/entity/projectile/FishingHook;FFLcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/MultiBufferSource;I)V", at = @At("STORE"), ordinal = 8, require = 0)
    private float creel$thirdPersonLineZ(float z, @Local(argsOnly = true) FishingHook hook, @Local(argsOnly = true, ordinal = 1) float partialTicks, @Local(ordinal = 0) Player owner) {
        return creel$thirdPersonComponent(owner, hook, partialTicks, z, 2);
    }
}
"""
mixin.write_text(source.strip() + "\n", encoding="utf-8")
for config in (root / "src/main/resources").glob("*.mixins.json"):
    data = json.loads(config.read_text(encoding="utf-8"))
    client = data.setdefault("client", [])
    if "FishingHookRendererMixin" not in client:
        client.append("FishingHookRendererMixin")
    config.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

# Fix the existing first-person swing Mixin's @ModifyVariable handler signature.
# In 1.20.1, Mixin requires the modified float followed by every argument
# of ItemInHandRenderer.renderArmWithItem(...).
swing = root / "src/main/java/io/github/esclovrrivulet/creel/mixin/FirstPersonSwingMixin.java"
if swing.exists():
    import re
    text = swing.read_text(encoding="utf-8")
    pattern = r"private\\s+float\\s+creel\\$noCastSwing\\s*\\(\\s*(?:final\\s+)?float\\s+(\\w+)\\s*,\\s*(?:[\\w.]+\\.)?ItemStack\\s+(\\w+)\\s*\\)"
    replacement = (
        r"private float creel$noCastSwing(float \\1, "
        r"net.minecraft.client.player.AbstractClientPlayer player, "
        r"float partialTick, float pitch, "
        r"net.minecraft.world.InteractionHand hand, float swingProgress, "
        r"ItemStack \\2, float equipProgress, "
        r"com.mojang.blaze3d.vertex.PoseStack poseStack, "
        r"net.minecraft.client.renderer.MultiBufferSource buffer, int packedLight)"
    )
    text, count = re.subn(pattern, replacement, text)
    if count != 1:
        raise SystemExit(f"Could not uniquely patch FirstPersonSwingMixin handler signature (matches={count})")
    swing.write_text(text, encoding="utf-8")
    print("Fixed FirstPersonSwingMixin handler signature.")
else:
    raise SystemExit("FirstPersonSwingMixin.java was not found in extracted source.")

print("Added fishing hook renderer mixin.")
