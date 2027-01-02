# Pre-registration: does the speed map beat the price?

Owner approved 2 January 2027. **Written before any speed map was compared with any result.** Only coverage was counted.

## The data
Betfair's free hub gives each runner a likely position (Leader, On-Pace, Off-Pace, Midfield, Off Midfield, Backmarker) and each race a pace
(Slow, Average, Fast).

| Set | Dates | Where it comes from | Use |
|---|---|---|---|
| Development | 1 Nov to 16 Dec 2026 | Fetched on 2 Jan 2027, after the races (`feeds-fetched-later/`); 14 and 16 Dec saved only after the races | Fit |
| Confirmation | 17 Dec 2026 to 31 Jan 2027 | Our own copies, saved before each race | One look |

**Is an after-the-race copy safe?** Betfair's current answer was compared with our own saved copies for 8,613 runners, 14 Dec to 1 Jan. Position
changed for none. Race pace changed for 35, early speed for 20, late speed for 31. Development therefore uses position first, and a pass must
come from the confirmation set, which has no such doubt. Not every one of those saved copies was taken before its race, so this is strong
evidence, not proof.

**Betfair's rated price is different: it changed for 3,784 of the 8,613 (44%).** Old rated prices fetched today are not what was
published before the race. Never backtest the ratings on them without first explaining those changes.

2024 to 31 October 2026 stays sealed, and maps for those dates are not fetched. The 2021–2023 dates sampled carry no speed map.

## The price to beat
Betfair starting price, margin removed, from Betfair's free monthly files, joined on Betfair's own selection number. The logit has a
free power on the price, fitted on development. Races need one winner, every starter priced, and a position for at least 80% of starters.
Runners without a position count as neutral.

Starting price is a hard mark on purpose. The map appears mid-morning, after Monty's 8:10am prices, so beating those could just mean
the map saw news the early price had not.

## Four questions, no others
1. **Up front:** is a Leader or On-Pace runner better than its price?
2. **Lone leader:** is the only Leader in a race better than its price?
3. **Soft lead:** is a Leader or On-Pace runner better than its price when the race is Slow?
4. **Run-on:** is an Off Midfield or Backmarker runner better than its price when the race is Fast?

Each is one 0/1 factor added to the price on its own. Early and late speed numbers are described on development only, because their
scale is not explained by the provider.

## Pass mark
- **Development:** fit each factor's size. Keep only factors whose size has the predicted plus sign. Freeze the sizes and post them on #260.
- **Confirmation:** average log-loss per race is better than price alone, one-sided p < 0.0125 (0.05 over four), with days kept together,
  and at least 1,500 races. Opened once, when Betfair's January file is in, about the first week of February.
- **Fail or too few races:** say so. Do not extend the dates, move the groups or add a fifth question to this test.

Also report, without using them to decide: by distance (up to 1,200 m, over), by track, and profit at starting price after commission.

## After a pass
It is offered to V7 as a versioned factor with an off switch, only for runs after the map is out (mid-morning), on the owner's yes. V6 is untouched.
Nothing here adds speed maps to the nightly edge hunter: it reads 2021–2023, which have none.
