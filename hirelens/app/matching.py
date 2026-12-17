"""Candidate-to-job matching: pure functions (no DB) so the maths is easy to test and explain."""
from dataclasses import dataclass, field

W_SKILLS, W_EXPERIENCE, W_RESUME = 0.65, 0.20, 0.15
MANDATORY_WEIGHT, PREFERRED_WEIGHT = 2.0, 1.0


@dataclass
class MatchResult:
    skill_match: float            # 0-100, weighted share of job skills the candidate has
    experience_fit: float         # 0-100
    suitability: float            # 0-100 composite used for ranking
    matched: list = field(default_factory=list)
    missing: list = field(default_factory=list)
    missing_mandatory: list = field(default_factory=list)

    @property
    def verdict(self):
        if self.suitability >= 70 and not self.missing_mandatory:
            return "Recommended"
        if self.suitability >= 50:
            return "Review"
        return "Weak fit"


def compute_match(candidate_skills, experience_years, resume_score, job_skills, min_experience):
    """job_skills: {skill_name: is_mandatory}.  Mandatory skills count double."""
    have = set(candidate_skills)
    total = matched_w = 0.0
    matched, missing, missing_mandatory = [], [], []
    for skill, mandatory in sorted(job_skills.items()):
        w = MANDATORY_WEIGHT if mandatory else PREFERRED_WEIGHT
        total += w
        if skill in have:
            matched_w += w
            matched.append(skill)
        else:
            missing.append(skill)
            if mandatory:
                missing_mandatory.append(skill)
    skill_pct = 100.0 * matched_w / total if total else 100.0
    exp = experience_years or 0
    exp_fit = 100.0 if not min_experience else min(exp / min_experience, 1.0) * 100
    resume = resume_score if resume_score is not None else 50
    suitability = W_SKILLS * skill_pct + W_EXPERIENCE * exp_fit + W_RESUME * resume
    return MatchResult(round(skill_pct, 1), round(exp_fit, 1), round(suitability, 1),
                       matched, missing, missing_mandatory)
