-- All nonstandard boss integration belongs here. Void Realm 2.3.2 has
-- obfuscated logic: standard health support is NOT a compatibility claim.
local M = {}
local bulletscopes = {}

local function Pack(...)
    return {n=select("#",...),...}
end
local function Source(fn)
    local info=debug.getinfo(fn,"S")
    return info and info.source and info.source:gsub("\\","/"):lower() or ""
end

local function FromMod(source,id,path)
    local localpath="/"..id.."/"..path
    local workshop="/workshop-"..id.."/"..path
    return source:sub(-#localpath)==localpath or source:sub(-#workshop)==workshop
end

-- DST 768513. Only used for a standard non-player Health whose class
-- setter has been replaced. Property assignment still updates the replica.
local function FinishCorpse(inst)
    inst.sg:GoToState("corpse")
    inst:PushEventImmediate("forcecorpsereplace")
end

local function IndependentSetVal(h,value,cause,attacker)
    local inst,old=h.inst,h.currenthealth
    local ceiling=h:GetMaxWithPenalty()
    local floor=math.min(h.minhealth or 0,ceiling)
    inst:PushEvent("pre_health_setval",{old_health=old,val=value})
    -- Never overwrite a transition completed by a synchronous listener.
    if not inst:IsValid() or inst.components.health~=h or h.currenthealth~=old then return end
    h.currenthealth=math.max(floor,math.min(value,ceiling))
    if value<=floor then
        inst:PushEvent("minhealth",{cause=cause,afflicter=attacker})
    end
    if old<=0 or h.currenthealth>0 then return end

    h.causeofdeath=attacker
    local corpse=CanEntityBecomeCorpse(inst)
    TheWorld:PushEvent("entity_death",{inst=inst,afflicter=attacker,cause=cause,corpsing=corpse})
    inst:PushEvent("death",{afflicter=attacker,cause=cause,corpsing=corpse})
    h.is_corpsing=corpse
    NotifyPlayerProgress("TotalEnemiesKilled",1,attacker)
    if h:CanFadeOut() then
        inst.persists=false
        inst:AddTag("NOCLICK")
        inst.erode_task=inst:DoTaskInTime(h.destroytime or 2,ErodeAway)
    elseif corpse then
        if inst:IsAsleep() then FinishCorpse(inst)
        else inst:ListenForEvent("entitysleep",FinishCorpse) end
    end
end

local function NativeHealthMethod(fn)
    if type(fn)~="function" then return false end
    local path=Source(fn):gsub("^@","")
    return path=="scripts/components/health.lua" or path=="components/health.lua"
        or path:match("/scripts/components/health%.lua$")~=nil
end

local function StandardWriter(h)
    local inst=h.inst
    if not inst or inst.isplayer or not inst.HasTag or inst:HasTag("player") or not debug or not debug.getinfo then return end
    local class=getmetatable(h)
    if type(class)~="table" or not NativeHealthMethod(class.GetMaxWithPenalty)
        or not NativeHealthMethod(class.CanFadeOut) then return end
    if NativeHealthMethod(class.SetVal) then return class.SetVal end
    return IndependentSetVal
end

-- Keep form transitions, boss counters and cause normalization. Ordinary
-- instance overrides on standard NPCs need not be identified by mod ID.
local function PreserveSetter(fn)
    if type(fn)~="function" then return false end
    local src=Source(fn)
    return FromMod(src,"2886753796","shadowworld.lua")
        or FromMod(src,"2886753796","epic/epic_ruin.lua")
        or FromMod(src,"2886753796","common/bugfix.lua")
        or FromMod(src,"3442966746","systems/shadowworld/lifecycle.lua")
        or FromMod(src,"3442966746","systems/epic_cross/epic_ruin.lua")
        or FromMod(src,"3442966746","core/compat/vanilla_fixes.lua")
        or FromMod(src,"3442966746","gameplay/hard/bosses/beequeen.lua")
        or FromMod(src,"3442966746","gameplay/hard/bosses/toadstool.lua")
end

-- Only identify installed limiters with both a matching source and closure.
-- Collect inner hooks first so two adjacent gates work in either load order.
local function FindGates(health)
    local inst=health.inst
    if not inst or (type(inst.epicarmor2hm)~="table" and health.I40Newhealth==nil)
        or not debug or not debug.getinfo or not debug.getupvalue or not debug.setupvalue then return end
    local visited,count,gates={},0,{}
    local function Visit(fn,parent,index)
        if type(fn)~="function" or visited[fn] or count>=64 then return end
        visited[fn]=true;count=count+1
        local values,slots,children={},{},{}
        local i=1
        while true do
            local name,value=debug.getupvalue(fn,i)
            if name==nil then break end
            values[name]=value;slots[name]=i
            if type(value)=="function" then children[#children+1]={value,i,name} end
            i=i+1
        end
        local source=Source(fn)
        local legacy=FromMod(source,"2886753796","epic/epic_armor.lua")
        local rework=FromMod(source,"3442966746","systems/epic_cross/epic_armor.lua")
        local limiter=FromMod(source,"3515569589","modmain.lua")
        local armor=((legacy and type(values.epic_data)=="table")
            or (rework and health._epic_armor_setval_hooked2hm and type(values.epicData)=="table"))
            and values.inst==inst and type(values.oldSetVal)=="function"
            and type(values.doDeltaList)=="function" and Source(values.doDeltaList)==source
        local super=limiter and type(health.I40Newhealth)=="number" and health.I40CanLim
            and type(values._SetVal)=="function" and slots.sp_lim_time~=nil and slots.sp_lim_max_epic~=nil
        for _,child in ipairs(children) do
            if child[3]=="oldSetVal" or child[3]=="_SetVal" then Visit(child[1],fn,child[2]) end
        end
        if armor or super then
            gates[#gates+1]={fn=fn,parent=parent,index=index,base=armor and slots.oldSetVal or slots._SetVal,super=super}
        else
            for _,child in ipairs(children) do Visit(child[1],fn,child[2]) end
        end
    end
    Visit(health.SetVal)
    if #gates>0 then return gates end
end

local function InvokeBullet(scope,val,cause,afflicter)
    local tokens=scope.tokens
    tokens[#tokens+1]={depth=scope.depth+1,used={},cause=cause,afflicter=afflicter}
    local result=Pack(pcall(scope.dispatch,scope.health,val,cause,afflicter))
    tokens[#tokens]=nil
    if not result[1] then error(result[2],0) end
    return unpack(result,2,result.n)
end

local function WrapGate(scope,gate,writer)
    local _,base=debug.getupvalue(gate.fn,gate.base)
    -- Keep the known adapter chain, including its shadow HP bookkeeping.
    if writer and not PreserveSetter(base) then base=writer end
    return function(self,value,why,who,...)
        local token=scope.tokens[#scope.tokens]
        if not token or token.used[gate] or scope.depth~=token.depth or self~=scope.health
            or why~=token.cause or who~=token.afflicter or value>self.currenthealth then
            return gate.fn(self,value,why,who,...)
        end
        token.used[gate]=true
        if not gate.super then return base(self,value,why,who,...) end
        -- Super Limit also checks a shadow HP field in IsDead and OnSave.
        -- Keep it accurate for synchronous death callbacks and on errors.
        self.I40Newhealth=value
        local result=Pack(pcall(base,self,value,why,who,...))
        self.I40Newhealth=self.currenthealth
        if not result[1] then error(result[2],0) end
        return unpack(result,2,result.n)
    end
end

function M.BulletSetVal(health,val,cause,afflicter)
    local running=bulletscopes[health]
    if running then return InvokeBullet(running,val,cause,afflicter) end
    local gates=FindGates(health)
    -- Pick a single writer before applying damage. Never retry after an
    -- event, an exception, a phase transition or a smaller-than-expected hit.
    local writer=val<health.currenthealth and StandardWriter(health) or nil
    if not gates then
        local setter=health.SetVal
        if writer and health.I40Newhealth==nil and not PreserveSetter(setter) then
            setter=writer
        end
        return setter(health,val,cause,afflicter)
    end
    local scope={health=health,depth=0,tokens={}}
    local oldslot=rawget(health,"SetVal")
    local root=health.SetVal
    -- Only replace the innermost delegate. An intermediate wrapper may
    -- forward to another gate which still needs to synchronize shadow HP.
    for i,gate in ipairs(gates) do
        gate.wrapper=WrapGate(scope,gate,i==1 and writer or nil)
        if gate.parent then debug.setupvalue(gate.parent,gate.index,gate.wrapper)
        else root=gate.wrapper end
    end
    scope.dispatch=function(...)
        scope.depth=scope.depth+1
        local result=Pack(pcall(root,...))
        scope.depth=scope.depth-1
        if not result[1] then error(result[2],0) end
        return unpack(result,2,result.n)
    end
    health.SetVal=scope.dispatch
    bulletscopes[health]=scope
    local result=Pack(pcall(InvokeBullet,scope,val,cause,afflicter))
    bulletscopes[health]=nil
    if health.SetVal==scope.dispatch then health.SetVal=oldslot end
    for i=#gates,1,-1 do
        local gate=gates[i]
        if gate.parent then
            local _,current=debug.getupvalue(gate.parent,gate.index)
            if current==gate.wrapper then debug.setupvalue(gate.parent,gate.index,gate.fn) end
        end
    end
    if not result[1] then error(result[2],0) end
    return unpack(result,2,result.n)
end

function M.Resolve(target)
    -- Arbitrary multipart redirect callbacks may mutate state and must not be
    -- guessed. Vanilla combat follows them for normal/planar damage; true and
    -- execute target the selected health component until an adapter is tested.
    return target
end
function M.Health(target)
    target = M.Resolve(target)
    return target and target.components and target.components.health, target
end
return M
