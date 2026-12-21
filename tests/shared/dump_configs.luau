-- Print the example game configs as JSON (sorted keys, full-precision
-- numbers) so tests/shared/check_shared.py can compare them with the
-- rendered benchmarks. Run: luau tests/shared/dump_configs.luau
local configs = {
	breath = require("../../examples/dragon-breath/DragonBreathConfig"),
	aura = require("../../examples/dragon-breath/DragonAuraConfig"),
	fireball = require("../../examples/dragon-fireball/FireballConfig"),
}

local function arrayLength(t)
	local n = 0
	for k in t do
		if type(k) ~= "number" or k ~= math.floor(k) or k < 1 then
			return nil
		end
		n += 1
	end
	for i = 1, n do
		if t[i] == nil then
			return nil
		end
	end
	return n
end

local function quote(s)
	s = s:gsub('[%c"\\]', function(c)
		if c == '"' then
			return '\\"'
		elseif c == "\\" then
			return "\\\\"
		end
		return string.format("\\u%04x", string.byte(c))
	end)
	return '"' .. s .. '"'
end

local function encode(v)
	local tv = type(v)
	if tv == "number" then
		assert(v == v and v ~= math.huge and v ~= -math.huge, "number cannot be JSON")
		if v == math.floor(v) and math.abs(v) < 2 ^ 53 then
			return string.format("%d", v)
		end
		return string.format("%.17g", v)
	elseif tv == "string" then
		return quote(v)
	elseif tv == "boolean" then
		return tostring(v)
	elseif tv == "table" then
		local n = arrayLength(v)
		if n and n > 0 then
			local parts = table.create(n)
			for i = 1, n do
				parts[i] = encode(v[i])
			end
			return "[" .. table.concat(parts, ",") .. "]"
		end
		local keys = {}
		for k in v do
			assert(type(k) == "string", "mixed table keys cannot be JSON")
			table.insert(keys, k)
		end
		table.sort(keys)
		local parts = {}
		for _, k in keys do
			table.insert(parts, quote(k) .. ":" .. encode(v[k]))
		end
		return "{" .. table.concat(parts, ",") .. "}"
	end
	error("cannot encode a " .. tv)
end

print(encode(configs))
