-- Start the actual animation on both peers during construction. One-shot
-- effects must also work when the first snapshot is the only network update.
local banks = {
    heart = "klbq_finale_heart_fx",
    fate = "klbq_finale_shot_fx",
    doom = "klbq_finale_doom_fx",
    finish = "klbq_finale_finish_fx",
}
local seen = {}

local function Make(style, part)
    local clip = style.."_"..part
    local bank = banks[part=="finish" and "finish" or style]
    local assets = {Asset("ANIM", "anim/"..bank..".zip")}
    local function fn()
        local inst = CreateEntity()
        inst.entity:AddTransform()
        inst.entity:AddAnimState()
        inst.entity:AddNetwork()
        inst:AddTag("FX")
        inst:AddTag("NOCLICK")
        inst:AddTag("NOBLOCK")
        inst.AnimState:SetBank(bank)
        inst.AnimState:SetBuild(bank)
        inst.AnimState:SetLightOverride(1)
        -- The finish and hit share an anchor. Keep their draw order stable.
        inst.AnimState:SetFinalOffset(part=="finish" and 5 or 3)
        if part~="finish" and (part~="trail" or style=="fate") then
            inst.AnimState:SetBloomEffectHandle("shaders/anim.ksh")
        end
        if part=="trail" then
            inst.AnimState:SetOrientation(ANIM_ORIENTATION.OnGround)
        end
        inst.AnimState:PlayAnimation(clip, false)
        inst.entity:SetPristine()
        if not seen[clip] then
            seen[clip] = true
            print("[KLBQ_FINALE_FX]", TheWorld.ismastersim and "server" or "client", clip)
        end
        if not TheWorld.ismastersim then return inst end
        inst.persists = false
        inst:ListenForEvent("animover", inst.Remove)
        inst:DoTaskInTime(3, inst.Remove)
        return inst
    end
    return Prefab("klbq_finale_"..clip.."_fx", fn, assets)
end

local prefabs = {}
for _,style in ipairs({"heart","fate","doom"}) do
    for _,part in ipairs({"flash","trail","burst"}) do
        prefabs[#prefabs+1] = Make(style, part)
    end
end
prefabs[#prefabs+1] = Make("doom", "finish")
return unpack(prefabs)
