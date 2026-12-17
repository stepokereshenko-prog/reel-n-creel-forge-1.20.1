from pathlib import Path
import json

root = Path(".")
base = root / "src/main/java/io/github/esclovrrivulet/creel"
mixin = base / "mixin/FishingHookRendererMixin.java"
mixin.parent.mkdir(parents=True, exist_ok=True)

source = r"""
package io.github.esclovrrivulet.creel.mixin;

import com.llamalad7.mixinextras.injector.ModifyExpressionValue;
import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import com.llamalad7.mixinextras.sugar.Local;
import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import io.github.esclovrrivulet.creel.client.RodLine;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.entity.FishingHookRenderer;
import net.minecraft.world.entity.Pose;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.entity.projectile.FishingHook;
import net.minecraft.world.phys.Vec3;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

import java.util.Map;
import java.util.WeakHashMap;

@Mixin(FishingHookRenderer.class)
public abstract class FishingHookRendererMixin {
    @Unique
    private static Map<FishingHook, Vec3> creel$renderStarts;

    @Unique
    private static Map<FishingHook, Vec3> creel$starts() {
        if (creel$renderStarts == null) {
            creel$renderStarts = new WeakHashMap<>();
        }
        return creel$renderStarts;
    }

    @ModifyExpressionValue(
        method = "render(Lnet/minecraft/world/entity/projectile/FishingHook;FFLcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/MultiBufferSource;I)V",
        at = @At(value = "INVOKE", target = "Lnet/minecraft/world/phys/Vec3;xRot(F)Lnet/minecraft/world/phys/Vec3;"),
        allow = 1
    )
    private Vec3 creel$captureRodOrigin(
        Vec3 handOffset,
        @Local(argsOnly = true) FishingHook hook,
        @Local(argsOnly = true, ordinal = 1) float partialTicks,
        @Local(ordinal = 0) Player owner
    ) {
        if (owner == null) return handOffset;
        Vec3 feet = owner.getPosition(partialTicks);
        Vec3 vanillaWorld = feet.add(handOffset).add(0.0D, owner.getEyeHeight(Pose.STANDING), 0.0D);
        Vec3 corrected = RodLine.start(owner, 0.0F, partialTicks, vanillaWorld);
        if (RodLine.lineRod(owner) != null) {
            creel$starts().put(hook, corrected);
        }
        return corrected.subtract(feet).subtract(0.0D, owner.getEyeHeight(Pose.STANDING), 0.0D);
    }

    @WrapOperation(
        method = "render(Lnet/minecraft/world/entity/projectile/FishingHook;FFLcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/MultiBufferSource;I)V",
        at = @At(value = "INVOKE", target = "Lnet/minecraft/client/renderer/entity/FishingHookRenderer;stringVertex(FFFLcom/mojang/blaze3d/vertex/VertexConsumer;Lcom/mojang/blaze3d/vertex/PoseStack$Pose;FF)V")
    )
    private void creel$replaceVanillaLine(
        float x, float y, float z, VertexConsumer buffer, PoseStack.Pose pose, float segmentStart, float segmentEnd,
        Operation<Void> original, @Local(argsOnly = true) FishingHook hook
    ) {
        Player owner = hook.getPlayerOwner();
        if (owner == null || RodLine.lineRod(owner) == null || !creel$starts().containsKey(hook)) {
            original.call(x, y, z, buffer, pose, segmentStart, segmentEnd);
        }
    }

    @Inject(
        method = "render(Lnet/minecraft/world/entity/projectile/FishingHook;FFLcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/MultiBufferSource;I)V",
        at = @At("TAIL")
    )
    private void creel$drawRodLine(
        FishingHook hook, float yaw, float partialTicks, PoseStack poseStack, MultiBufferSource buffers, int packedLight,
        CallbackInfo ci
    ) {
        Vec3 start = creel$starts().remove(hook);
        Player owner = hook.getPlayerOwner();
        if (start == null || owner == null || RodLine.lineRod(owner) == null) return;

        Vec3 bobber = hook.getPosition(partialTicks);
        VertexConsumer line = buffers.getBuffer(RenderType.entityTranslucent(RodLine.DOT_TEXTURE));
        RodLine.draw(
            (float) (start.x - bobber.x), (float) (start.y - bobber.y), (float) (start.z - bobber.z),
            bobber.x, bobber.y, bobber.z, packedLight, RodLine.taut(hook, partialTicks),
            poseStack.last(), line
        );
    }
}
"""

mixin.write_text(source.strip() + "\n", encoding="utf-8")

# Allow the rod model and line tension to transition smoothly between fight states.
flex = base / "client/RodFlex.java"
text = flex.read_text(encoding="utf-8")
text = text.replace("public static final boolean GLIDE_BETWEEN_STAGES = false;", "public static final boolean GLIDE_BETWEEN_STAGES = true;")
flex.write_text(text, encoding="utf-8")

for config in (root / "src/main/resources").glob("*.mixins.json"):
    data = json.loads(config.read_text(encoding="utf-8"))
    client = data.setdefault("client", [])
    client = [name for name in client if name != "FirstPersonSwingMixin"]
    data["client"] = client
    if "FishingHookRendererMixin" not in client:
        client.append("FishingHookRendererMixin")
    if "GameRendererInvoker" not in client:
        client.append("GameRendererInvoker")
    config.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

print("Connected the custom rod line renderer and enabled interpolated fight tension.")
