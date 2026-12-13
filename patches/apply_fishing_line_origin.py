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


}
"""
mixin.write_text(source.strip() + "\n", encoding="utf-8")
for config in (root / "src/main/resources").glob("*.mixins.json"):
    data = json.loads(config.read_text(encoding="utf-8"))
    client = data.setdefault("client", [])
    # Disable the broken optional swing-only Mixin; its handler signature is incompatible with Forge 1.20.1.
    client = [name for name in client if name != "FirstPersonSwingMixin"]
    data["client"] = client
    if "FishingHookRendererMixin" not in client:
        client.append("FishingHookRendererMixin")
    config.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

print("Added fishing hook renderer mixin.")
