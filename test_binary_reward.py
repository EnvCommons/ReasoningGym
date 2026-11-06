"""Offline tests for the binary reward (base_env.binary_score): 1.0 for a correct answer, else 0.0.

reasoning_gym's default scorer gives substring credit (len(oracle)/len(answer)), so "-18" used to
earn 0.67 against the expected "-1" (rollout 6da2e41d, basic_arithmetic train_old 219).
"""
import pytest
import reasoning_gym

from algorithmic.letter_counting import LetterCounting
from arithmetic.basic_arithmetic import BasicArithmetic
from base_env import SubmitAnswerInput, binary_score


def entry(answer):
    return {"question": "", "answer": answer, "metadata": {}}


@pytest.fixture(scope="module")
def default_scored():
    return reasoning_gym.create_dataset("basic_arithmetic", size=1, seed=42)


@pytest.mark.parametrize("answer, oracle, reward", [
    ("-18", "-1", 0.0),        # the substring case: raw 0.67
    ("x = -1", "-1", 0.0),     # raw 0.33
    ("-1", "-1", 1.0),
    (" -1\n", "-1", 1.0),
    ("-1.0", "-1", 1.0),
    ("1", "-1", 0.0),
    ("", "-1", 0.0),
    ("1e5", "100000", 0.0),    # only plain decimals compare as numbers (a base-16 "1e5" is not 1e5)
    ("9 1 8\n1 2 3 ", "9 1 8\n1 2 3", 1.0),
    ("Yes", "Yes", 1.0),
    ("yes", "Yes", 0.0),
])
def test_default_scorer_is_binary(default_scored, answer, oracle, reward):
    got, raw = binary_score(default_scored, answer, entry(oracle))
    assert got == reward
    assert 0.0 <= raw <= 1.0


def test_substring_credit_is_gone(default_scored):
    got, raw = binary_score(default_scored, "-18", entry("-1"))
    assert got == 0.0 and raw == pytest.approx(2 / 3)


def test_own_scorer_partial_credit_earns_zero():
    ds = reasoning_gym.create_dataset("rush_hour", size=1, seed=42)
    got, raw = binary_score(ds, "A+1", ds[0])  # parses as moves but does not solve the board: raw 0.01
    assert raw < 1.0 and got == 0.0


@pytest.mark.asyncio
@pytest.mark.parametrize("cls", [BasicArithmetic, LetterCounting])
@pytest.mark.parametrize("split", ["train", "train_old"])
async def test_submit_answer_rewards_are_0_or_1(cls, split):
    for task_id in range(5):
        env = cls({"task_id": str(task_id), "split": split})
        right = await env.submit_answer(SubmitAnswerInput(answer=str(env.entry["answer"])))
        wrong = await env.submit_answer(SubmitAnswerInput(answer=str(env.entry["answer"]) + "7"))
        assert right.reward == 1.0 and right.metadata["score"] == 1.0
        assert wrong.reward == 0.0 and "Partially" not in wrong.blocks[0].text


@pytest.mark.asyncio
async def test_rollout_6da2e41d_now_scores_zero():
    env = BasicArithmetic({"task_id": "219", "split": "train_old"})
    assert env.entry["answer"] == "-1"
    out = await env.submit_answer(SubmitAnswerInput(answer="-18"))
    assert out.reward == 0.0
    assert out.metadata["raw_score"] == pytest.approx(2 / 3)
