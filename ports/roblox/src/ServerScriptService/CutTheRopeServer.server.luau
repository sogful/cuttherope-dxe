local players = game:GetService("Players")


players.CharacterAutoLoads = false
local function removeCharacter(character)
	character:Destroy()
end
local function joined(player)
	player.DevComputerMovementMode = Enum.DevComputerMovementMode.Scriptable
	player.DevTouchMovementMode = Enum.DevTouchMovementMode.Scriptable
	player.CharacterAdded:Connect(removeCharacter)
	if player.Character then removeCharacter(player.Character) end
end
players.PlayerAdded:Connect(joined)
for _, player in ipairs(players:GetPlayers()) do joined(player) end
