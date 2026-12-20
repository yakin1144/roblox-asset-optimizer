-- Minimal test helpers for the Luau CLI.
local T = { passed = 0, failed = 0 }

function T.test(name, fn)
	local ok, err = pcall(fn)
	if ok then
		T.passed += 1
		print("  ok    " .. name)
	else
		T.failed += 1
		print("  FAIL  " .. name .. "\n        " .. tostring(err))
	end
end

function T.eq(a, b, msg)
	if a ~= b then
		error(("%sexpected %s, got %s"):format(msg and (msg .. ": ") or "", tostring(b), tostring(a)), 2)
	end
end

function T.near(a, b, eps, msg)
	if math.abs(a - b) > (eps or 1e-6) then
		error(("%sexpected %s +- %s, got %s"):format(msg and (msg .. ": ") or "", tostring(b), tostring(eps or 1e-6), tostring(a)), 2)
	end
end

function T.truthy(v, msg)
	if not v then
		error(msg or "expected a true value", 2)
	end
end

function T.errors(fn, pattern)
	local ok, err = pcall(fn)
	if ok then
		error("expected an error" .. (pattern and (" matching '" .. pattern .. "'") or ""), 2)
	end
	if pattern and not tostring(err):find(pattern) then
		error(("error '%s' does not match '%s'"):format(tostring(err), pattern), 2)
	end
end

function T.finish(name)
	print(("%s: %d passed, %d failed"):format(name, T.passed, T.failed))
	if T.failed > 0 then
		error(name .. ": tests failed", 0)
	end
end

return T
