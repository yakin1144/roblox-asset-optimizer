-- A Script inside the part. In Properties, set its RunContext to Client.
local emitter = script.Parent:WaitForChild("Attachment"):WaitForChild("Flipbook")
local cycle = emitter.Lifetime.Max

-- A looping effect: one particle per cycle, each playing the whole flipbook.
while true do
	emitter:Clear()
	emitter:Emit(1)
	task.wait(cycle)
end

-- A one-shot instead: call emitter:Clear() and emitter:Emit(1) once, when it should play.