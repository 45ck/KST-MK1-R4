----------------------------- MODULE Playback -----------------------------
EXTENDS Naturals, TLC

\* This is the offline animation player. A state is <<mode, frame>>.
\* Events describe classes of inputs, with one JS witness for each class.
CONSTANT Last
ASSUME Last = 1200
VARIABLE player

Start == <<"paused", 0>>
Init == player = Start

Commands == {"reset", "play", "pause"}
Seeks == {"start", "middle", "end"}
InvalidSeeks == {"badSeek", "fractional"}
Accepted == {"good", "limit", "atAngleLimit"}
Rejected == {"stale", "future", "missingClock", "missingAngle", "outOfRange",
             "negativeAngle", "missingSetting", "overSetting", "negativeSetting",
             "replay", "skip"}
Events == Commands \cup Seeks \cup InvalidSeeks \cup Accepted \cup Rejected

\* Resolve commands before frame processing. Only reset can clear a fault.
After(p, e) ==
    LET m == p[1]
        f == p[2]
    IN IF e = "reset" THEN Start
       ELSE IF m = "fault" THEN p
       ELSE CASE e \in InvalidSeeks -> <<"fault", f>>
              [] e = "start" -> Start
              [] e = "middle" -> <<"paused", 600>>
              [] e = "end" -> <<"complete", Last>>
              [] e = "pause" -> IF m = "playing" THEN <<"paused", f>> ELSE p
              [] e = "play" -> IF m = "paused" THEN <<"playing", f>> ELSE p
              [] e \in Rejected -> IF m = "playing" THEN <<"fault", f>> ELSE p
              [] e \in Accepted -> IF m # "playing" THEN p
                                   ELSE IF f + 1 = Last THEN <<"complete", Last>>
                                   ELSE <<"playing", f + 1>>

\* Emit the complete labelled relation, including inputs that leave p unchanged.
\* The marker is always TRUE. It does not constrain the reachable state space.
Step(e) ==
    /\ player' = After(player, e)
    /\ PrintT(<<"edge", player[1], player[2], e, player'[1], player'[2]>>)
Next == \E e \in Events : Step(e)

InBounds ==
    \/ player \in ({"paused","playing"} \X (0..(Last-1)))
    \/ player = <<"complete", Last>>
    \/ player \in ({"fault"} \X (0..Last))
ResetWorks == After(player, "reset") = Start
Sticky == player[1] = "fault" =>
    \A e \in Events \ {"reset"} : After(player,e) = player
InvalidFreezes == player[1] = "playing" =>
    \A e \in Rejected : After(player,e) = <<"fault",player[2]>>
Forward == player[1] = "playing" =>
    \A e \in Accepted : After(player,e)[2] = player[2] + 1

\* A continuously playing user receives a valid sample eventually.
\* A user who remains in fault eventually presses reset. These are assumptions.
Advance == /\ player[1] = "playing"
           /\ player' = After(player,"good")
Recover == /\ player[1] = "fault"
           /\ player' = Start
Spec == Init /\ [][Next]_player /\ WF_player(Advance) /\ WF_player(Recover)
NoStall == (player[1] = "playing") ~> (player[1] # "playing")
Recovery == (player[1] = "fault") ~> (player = Start)
=============================================================================
