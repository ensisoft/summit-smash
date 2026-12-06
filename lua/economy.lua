--
-- The economic model, shared by the player and the CPU. It's a plain module (use it with
-- Lua's require function with the ws:// path of this file) that doesn't know anything about the game: each side has a state table (NewState) and
-- the model evaluates it and returns what happened.
--
-- The income of a turn is base income * tax rate. The people don't like taxes: the unrest (0 .. 100) moves towards a level
-- that depends on the tax rate (nothing below kCalmTax percent, kUnrestPerTax per percent above it) and on the reputation
-- (a low reputation pulls the level up, a high one down). The higher the unrest the more likely it is that something happens
-- when the taxes are collected:
--   strike - the people down tools: no income, and the people are angrier (unrest goes up)
--   revolt - only when the unrest is high: no income and the rebels steal gunpowder and cannon balls, then the anger
--            blows over (unrest goes down)
-- An incident is not over in one turn: a strike lasts 1 - 2 rounds and a revolt 2 - 3 rounds (the round when it starts counts).
-- While it is going on there is no income (a revolt keeps stealing a little every round) and no new incident starts. Every round
-- there's a chance that it ends early, the lower the unrest the better the chance. The player can also end it at once with crowd
-- control (CrowdControl) for money and reputation, which makes the people angrier: the next incident is more likely.
--
-- The reputation (0 .. 100) is the standing of the ruler. Crowd control costs it, it recovers slowly in rounds without an
-- incident when the tax is reasonable.
--
-- The shop sells gunpowder and cannon balls for money (Economy.kShopItems, Economy.Buy). Crowd control (see CrowdControl) and the repair
-- of the castle (Economy.Repair, the price depends on the damage) have their own prices.
--
-- Usage:
--   local state = Economy.NewState(20)               -- a side with a 20% tax rate
--   local result = Economy.Evaluate(state)           -- collect the taxes. Changes the state.
--   result.outcome   'income', 'strike', 'revolt' (an incident has just started) or 'ongoing' (it goes on)
--   result.kind      the kind of the incident ('strike' or 'revolt') for 'strike', 'revolt' and 'ongoing', and for 'income'
--                    when an incident just ended, else nil
--   result.ended     true when an incident has just ended (the taxes are collected normally that round)
--   result.income    the money that was added (0 when the outcome is not 'income')
--   result.loot      the gunpowder that the rebels took, result.loot_balls the cannon balls
--   Economy.Evaluate(state, roll, end_roll)          -- with given rolls (0 .. 1) instead of random ones, for testing
--   local cc = Economy.CrowdControl(state)           -- cc.ok, cc.money, cc.reputation (the price) or cc.reason when not ok
--

local Economy = {}

Economy.kStartMoney      = 150
Economy.kStartPowder     = 80.0   -- the gunpowder at the start of the game (units; a unit is half of what it was: the load of a shot goes in steps of one unit, 20 per 1.0)
Economy.kStartBalls      = 10
Economy.kStartTax        = 20      -- percent
Economy.kStartUnrest     = 10.0
Economy.kStartReputation = 50.0
Economy.kMinTax          = 0
Economy.kMaxTax          = 60
Economy.kTaxStep         = 2.5     -- percent: the steps of the tax rate (the keys + and -, the spin box of the office)

local kBaseIncome     = 550     -- the income at 100% tax (was 1000, then 650, 500)
local kCalmTax        = 5       -- no pressure from taxes at or below this (was 10)
local kUnrestPerTax   = 2.2     -- unrest level (target) per tax percent over kCalmTax
local kUnrestDrift    = 0.4     -- how much of the distance to the target the unrest moves per turn
local kRepUnrest      = 0.5     -- the unrest target moves by this much per reputation point under (up) or over (down) 50
local kStrikeChance   = 0.7     -- strike chance at 100 unrest, grows with the square of the unrest
local kStrikeAnger    = 10.0    -- unrest added by a strike
local kRevolt0        = 70.0    -- the unrest where revolts start
local kRevoltChance   = 0.3     -- revolt chance at 100 unrest, grows linearly from kRevolt0
local kRevoltCalm     = 25.0    -- unrest removed by a revolt
local kRevoltLoot     = 0.3     -- the part of the gunpowder and the cannon balls that the rebels take when a revolt starts
local kRevoltLootOn   = 0.1     -- ... and every further round of the revolt
local kStrikeRounds   = { 1, 2 }
local kRevoltRounds   = { 2, 3 }
local kEarlyEndBelow  = 60.0    -- an incident can end early when the unrest is under this: the chance is 0 at this level
local kEarlyEndMax    = 0.6     -- ... and this at 0 unrest
local kEndRelief      = 10.0    -- unrest removed when an incident ends
local kRepRecover     = 3.0     -- reputation gained in a round without an incident when the tax is at most kReasonableTax
local kReasonableTax  = 30
-- Crowd control: the price (money, reputation) and the unrest that it adds
-- The shop: the items by name. 'amount' is added to the state field of the same name for the 'price' in money.
Economy.kShopItems = {
    powder = { amount = 20, price = 100 },   -- 5 money per unit: a normal shot (load 1.2) burns 24 units
    balls  = { amount = 5,  price = 100 },   -- 20 per ball
}

-- Repairing the castle: the price is the damage that is repaired in points (the sum of the damage levels of the tiles, a destroyed
-- tile is level 3) times the price of a point. One repair fixes a chunk of the damage (kRepairChunk points, the most damaged tiles first).
Economy.kRepairPerPoint = 3     -- the blast of a hit (5 x 5 tiles) does up to about 35 points of damage: the price of a hit is about 100
Economy.kRepairChunk    = 30    -- a repair fixes this many points of damage at the most (about one hit): a bigger damage takes several repairs

-- A new cannon (the shop sells one when there is a free cannon spot, the game places it).
Economy.kCannonPrice = 350

local kCrowdControl = {
    strike = { money = 200, reputation = 15, unrest = 15.0 },
    revolt = { money = 400, reputation = 25, unrest = 25.0 },
}

-- A new state for a side: money, gunpowder, cannon balls, the tax rate (percent), the unrest, the reputation and the incident that
-- is going on (nil, or a table with the kind and the rounds left).
function Economy.NewState(tax)
    return {
        money      = Economy.kStartMoney,
        powder     = Economy.kStartPowder,
        balls      = Economy.kStartBalls,
        tax        = tax or Economy.kStartTax,
        unrest     = Economy.kStartUnrest,
        reputation = Economy.kStartReputation,
        incident   = nil
    }
end

-- Change the tax rate by a number of steps (negative = lower), within the limits.
function Economy.ChangeTax(state, steps)
    state.tax = math.max(Economy.kMinTax, math.min(Economy.kMaxTax, state.tax + steps * Economy.kTaxStep))
end

-- The level of unrest that a tax rate (and a reputation) pulls the people towards.
function Economy.GetUnrestTarget(tax, reputation)
    reputation = reputation or Economy.kStartReputation
    return math.max(0.0, math.min(100.0, (tax - kCalmTax) * kUnrestPerTax + (50.0 - reputation) * kRepUnrest))
end

function Economy.GetStrikeChance(unrest)
    return kStrikeChance * (unrest / 100.0) ^ 2
end

function Economy.GetRevoltChance(unrest)
    if unrest <= kRevolt0 then
        return 0.0
    end
    return kRevoltChance * (unrest - kRevolt0) / (100.0 - kRevolt0)
end

-- The chance that an incident ends early in a round, by the unrest.
function Economy.GetEarlyEndChance(unrest)
    return kEarlyEndMax * math.max(0.0, math.min(1.0, (kEarlyEndBelow - unrest) / kEarlyEndBelow))
end

local function Take(state, fraction, result)
    result.loot       = math.floor(state.powder * fraction)
    result.loot_balls = math.floor(state.balls * fraction)
    state.powder = state.powder - result.loot
    state.balls  = state.balls - result.loot_balls
end

local function Collect(state, result)
    result.outcome = 'income'
    result.income  = math.floor(kBaseIncome * state.tax / 100.0)
    state.money    = state.money + result.income
end

-- Collect the taxes. The unrest moves towards the level that the tax rate and the reputation cause. If an incident is going on it
-- goes on or ends, else the dice (roll, 0 .. 1) decide whether the people work, strike or revolt. Changes the state and returns the
-- result table (see above).
function Economy.Evaluate(state, roll, end_roll)
    roll     = roll or (util.Random(0, 10000) / 10000.0)
    end_roll = end_roll or (util.Random(0, 10000) / 10000.0)
    local target = Economy.GetUnrestTarget(state.tax, state.reputation)
    state.unrest = state.unrest + (target - state.unrest) * kUnrestDrift
    local revolt = Economy.GetRevoltChance(state.unrest)
    local strike = Economy.GetStrikeChance(state.unrest)
    local result = { outcome = 'income', income = 0, loot = 0, loot_balls = 0, roll = roll, strike_chance = strike, revolt_chance = revolt }

    local incident = state.incident
    if incident then
        -- rounds_left is the number of rounds that it still goes on, after the round that it started in
        if incident.rounds_left <= 0 or end_roll < Economy.GetEarlyEndChance(state.unrest) then
            -- it's over: the taxes are collected as usual
            state.incident = nil
            state.unrest = math.max(0.0, state.unrest - kEndRelief)
            result.kind  = incident.kind
            result.ended = true
            Collect(state, result)
        else
            incident.rounds_left = incident.rounds_left - 1
            result.outcome = 'ongoing'
            result.kind    = incident.kind
            if incident.kind == 'revolt' then
                Take(state, kRevoltLootOn, result)
            end
        end
    elseif roll < revolt then
        local rounds = util.Random(kRevoltRounds[1], kRevoltRounds[2])
        state.incident = { kind = 'revolt', rounds_left = rounds - 1 }
        result.outcome = 'revolt'
        result.kind    = 'revolt'
        Take(state, kRevoltLoot, result)
        state.unrest = math.max(0.0, state.unrest - kRevoltCalm)
    elseif roll < revolt + strike then
        local rounds = util.Random(kStrikeRounds[1], kStrikeRounds[2])
        state.incident = { kind = 'strike', rounds_left = rounds - 1 }
        result.outcome = 'strike'
        result.kind    = 'strike'
        state.unrest = math.min(100.0, state.unrest + kStrikeAnger)
    else
        Collect(state, result)
        -- a quiet round and a reasonable tax: the reputation recovers a little
        if state.tax <= kReasonableTax then
            state.reputation = math.min(100.0, state.reputation + kRepRecover)
        end
    end
    result.unrest     = state.unrest
    result.reputation = state.reputation
    return result
end

-- The price of ending the incident that is going on with crowd control: money, reputation. Nil when there is no incident.
function Economy.GetCrowdControlPrice(state)
    if not state.incident then
        return nil
    end
    local price = kCrowdControl[state.incident.kind]
    return price.money, price.reputation
end

-- End the incident at once. Costs money and reputation and makes the people angrier (unrest goes up). Returns a table: ok = true
-- and the price (money, reputation) or ok = false and the reason ('no_incident' or 'no_money').
function Economy.CrowdControl(state)
    if not state.incident then
        return { ok = false, reason = 'no_incident' }
    end
    local price = kCrowdControl[state.incident.kind]
    if state.money < price.money then
        return { ok = false, reason = 'no_money', money = price.money, reputation = price.reputation }
    end
    local kind = state.incident.kind
    state.money      = state.money - price.money
    state.reputation = math.max(0.0, state.reputation - price.reputation)
    state.unrest     = math.min(100.0, state.unrest + price.unrest)
    state.incident   = nil
    return { ok = true, kind = kind, money = price.money, reputation = price.reputation }
end

-- The damage points that one repair fixes at the most, for a castle that has this many points of damage.
function Economy.GetRepairChunk(points)
    return math.min(points, Economy.kRepairChunk)
end

-- The price of repairing a castle that has this many damage points.
function Economy.GetRepairPrice(points)
    return points * Economy.kRepairPerPoint
end

-- Pay for the repair of a castle that has this many damage points. Returns a table: ok = true and the price, or ok = false and the
-- reason ('nothing' when there's no damage, 'no_money'). The caller repairs the castle when ok.
function Economy.Repair(state, points)
    if points <= 0 then
        return { ok = false, reason = 'nothing' }
    end
    local price = Economy.GetRepairPrice(points)
    if state.money < price then
        return { ok = false, reason = 'no_money', price = price }
    end
    state.money = state.money - price
    return { ok = true, price = price }
end

-- Pay for a cannon. Returns a table: ok = true and the price, or ok = false and the reason ('no_money'). The caller places the cannon.
function Economy.BuyCannon(state)
    if state.money < Economy.kCannonPrice then
        return { ok = false, reason = 'no_money', price = Economy.kCannonPrice }
    end
    state.money = state.money - Economy.kCannonPrice
    return { ok = true, price = Economy.kCannonPrice }
end

-- Buy an item of the shop ('powder' or 'balls'). Returns a table: ok = true, or ok = false and the reason ('no_such_item' or 'no_money').
function Economy.Buy(state, item)
    local shop = Economy.kShopItems[item]
    if not shop then
        return { ok = false, reason = 'no_such_item' }
    end
    if state.money < shop.price then
        return { ok = false, reason = 'no_money' }
    end
    state.money = state.money - shop.price
    state[item] = state[item] + shop.amount
    return { ok = true, item = item, amount = shop.amount, price = shop.price }
end

return Economy
