---------------------- MODULE KestrelEvidenceBundle ----------------------
EXTENDS Naturals, TLC

VARIABLES state,
          synthetic,
          personalData,
          clinicalClaim,
          physicalSafetyClaim,
          hashesVerified,
          schemasVerified,
          hasWearers,
          hasMotions,
          modelChanged

vars == <<state, synthetic, personalData, clinicalClaim,
          physicalSafetyClaim, hashesVerified, schemasVerified,
          hasWearers, hasMotions, modelChanged>>

States == {"Unseen", "Loaded", "Verified", "Rejected", "Released"}

Safe == synthetic
        /\ ~personalData
        /\ ~clinicalClaim
        /\ ~physicalSafetyClaim
        /\ hashesVerified
        /\ schemasVerified
        /\ hasWearers
        /\ hasMotions

Init == /\ state = "Unseen"
        /\ synthetic \in BOOLEAN
        /\ personalData \in BOOLEAN
        /\ clinicalClaim \in BOOLEAN
        /\ physicalSafetyClaim \in BOOLEAN
        /\ hashesVerified \in BOOLEAN
        /\ schemasVerified \in BOOLEAN
        /\ hasWearers \in BOOLEAN
        /\ hasMotions \in BOOLEAN
        /\ modelChanged = FALSE

Load == /\ state = "Unseen"
        /\ state' = "Loaded"
        /\ UNCHANGED <<synthetic, personalData, clinicalClaim,
                        physicalSafetyClaim, hashesVerified, schemasVerified,
                        hasWearers, hasMotions, modelChanged>>

VerifyAccept == /\ state = "Loaded"
                /\ Safe
                /\ state' = "Verified"
                /\ UNCHANGED <<synthetic, personalData, clinicalClaim,
                                physicalSafetyClaim, hashesVerified, schemasVerified,
                                hasWearers, hasMotions, modelChanged>>

VerifyReject == /\ state = "Loaded"
                /\ ~Safe
                /\ state' = "Rejected"
                /\ UNCHANGED <<synthetic, personalData, clinicalClaim,
                                physicalSafetyClaim, hashesVerified, schemasVerified,
                                hasWearers, hasMotions, modelChanged>>

Release == /\ state = "Verified"
           /\ state' = "Released"
           /\ modelChanged' = TRUE
           /\ UNCHANGED <<synthetic, personalData, clinicalClaim,
                           physicalSafetyClaim, hashesVerified, schemasVerified,
                           hasWearers, hasMotions>>

Terminal == /\ state \in {"Rejected", "Released"}
            /\ UNCHANGED vars

Next == Load \/ VerifyAccept \/ VerifyReject \/ Release \/ Terminal

Spec == Init
        /\ [][Next]_vars
        /\ WF_vars(Load)
        /\ WF_vars(VerifyAccept)
        /\ WF_vars(VerifyReject)
        /\ WF_vars(Release)

TypeOK == /\ state \in States
          /\ synthetic \in BOOLEAN
          /\ personalData \in BOOLEAN
          /\ clinicalClaim \in BOOLEAN
          /\ physicalSafetyClaim \in BOOLEAN
          /\ hashesVerified \in BOOLEAN
          /\ schemasVerified \in BOOLEAN
          /\ hasWearers \in BOOLEAN
          /\ hasMotions \in BOOLEAN
          /\ modelChanged \in BOOLEAN

ReleasedSafe == state = "Released" => Safe
RejectedUnchanged == state = "Rejected" => ~modelChanged
VerifiedHasInputs == state = "Verified" => hasWearers /\ hasMotions
NoPrivateRelease == state = "Released" => ~personalData
NoClaimingRelease == state = "Released" => ~clinicalClaim /\ ~physicalSafetyClaim

SafeProgress == (state = "Loaded" /\ Safe) ~> (state = "Released")
UnsafeProgress == (state = "Loaded" /\ ~Safe) ~> (state = "Rejected")

=============================================================================
