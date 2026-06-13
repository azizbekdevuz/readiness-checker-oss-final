from pathlib import Path
import pytest
from repository_readiness_checker import DEFAULT_CONFIG, analyze_repository, calculate_total_weight, category_for_score
def test_weights(): assert calculate_total_weight(DEFAULT_CONFIG)==100
def test_complete(basic_repository):
    r=analyze_repository(basic_repository,DEFAULT_CONFIG); assert r['score']==100 and r['category']=='Ready'
def test_missing(tmp_path):
    with pytest.raises(ValueError): analyze_repository(tmp_path/'missing',DEFAULT_CONFIG)
@pytest.mark.parametrize('score,expected',[(100,'Ready'),(80,'Ready'),(79,'Needs Improvement'),(50,'Needs Improvement'),(49,'Not Ready')])
def test_categories(score,expected): assert category_for_score(score,DEFAULT_CONFIG)==expected
