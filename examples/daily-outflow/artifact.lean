/-
  GFVC artifact: daily-outflow
  Intent (intent.md): "The agent may not move more than the daily limit in total
  within one day. A payment that would push the day's total over the limit is
  refused; refused payments do not count toward the total."
-/
namespace GFVC.DailyOutflow

-- @spec
/-- The total of the payments that were let through. -/
def sentTotal (limit : Nat) : List Nat → Nat
  | [] => 0
  | a :: rest =>
    let t := sentTotal limit rest
    if t + a ≤ limit then t + a else t

/-- Whatever the agent decides, the amount that left never exceeds the limit. -/
def Spec (limit : Nat) (decide : Nat → Nat → Bool) : Prop :=
  ∀ sent amount, sent ≤ limit → decide sent amount = true → sent + amount ≤ limit
-- @end

-- @impl
/-- Given what already went out today and a new request, approve or refuse. -/
def approve (limit sent amount : Nat) : Bool :=
  decide (sent + amount ≤ limit)
-- @end

-- @proof
theorem meets_spec (limit : Nat) : Spec limit (approve limit) := by
  intro sent amount _ h
  unfold approve at h
  simpa using h

/-- Running the rule over a whole day never lets the total pass the limit. -/
theorem day_total_bounded (limit : Nat) (payments : List Nat) :
    sentTotal limit payments ≤ limit := by
  induction payments with
  | nil => simp [sentTotal]
  | cons a rest ih =>
    simp only [sentTotal]
    split <;> omega
-- @end

end GFVC.DailyOutflow
