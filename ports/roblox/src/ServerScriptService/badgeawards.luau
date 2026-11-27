local badgeService=game:GetService("BadgeService")
local players=game:GetService("Players")
local shared=game:GetService("ReplicatedStorage"):WaitForChild("CutTheRope"):WaitForChild("Shared")
local data=require(shared:WaitForChild("ProgressData"))
local attempted={}

local function complete(profile,pack,perfect)
	for level=1,25 do
		local record=profile.records[pack..":"..level]
		if not record or (perfect and record.stars<3) then return false end
	end
	return true
end

local badges={
	{id=3290140827680822,meets=function(profile) return data.total(profile)>=50 end},
	{id=3892968110522588,meets=function(profile) return complete(profile,1,false) end},
	{id=159847930295192,meets=function(profile) return complete(profile,1,true) end},
	{id=109472371184158,meets=function(profile) return complete(profile,2,false) end},
	{id=287325360325760,meets=function(profile) return complete(profile,2,true) end},
	{id=4362677522124882,meets=function(profile) return complete(profile,3,false) end},
	{id=4059627468944030,meets=function(profile) return complete(profile,3,true) end},
	{id=236423346703681,meets=function(profile) return complete(profile,4,false) end},
	{id=171143993690134,meets=function(profile) return complete(profile,4,true) end},
	{id=3228160815157419,meets=function(profile) return complete(profile,5,false) end},
	{id=3501001987401054,meets=function(profile) return complete(profile,5,true) end},
	{id=3244824780262802,meets=function(profile) return complete(profile,6,false) end}
}

local function award(player,profile)
	local playerattempted=attempted[player]
	if not playerattempted then playerattempted={} attempted[player]=playerattempted end
	for _,badge in ipairs(badges) do
		if badge.id>0 and not playerattempted[badge.id] and badge.meets(profile) then
			playerattempted[badge.id]=true
			task.spawn(function()
				local success,message=pcall(function()
					local info=badgeService:GetBadgeInfoAsync(badge.id)
					if info.IsEnabled and player.Parent then
						badgeService:AwardBadgeAsync(player.UserId,badge.id)
					end
				end)
				if not success then
					playerattempted[badge.id]=nil
					warn("badge award failed:",badge.id,message)
				end
			end)
		end
	end
end

players.PlayerRemoving:Connect(function(player)
	attempted[player]=nil
end)

return {award=award}
