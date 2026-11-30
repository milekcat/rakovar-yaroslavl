"""Whole-level replays for the server-validated arcade."""
import json
from pathlib import Path

import pytest

import marina
import marina_rules as rules
import puzzle_engine


PATHS=json.loads(Path(__file__).with_name('unified_game_paths.json').read_text('utf8'))


@pytest.mark.parametrize('route',PATHS,ids=lambda path:f"island-{path['level']:02}")
def test_every_match_four_island_has_a_winning_replay(route):
    level=route['level'];seed=101*level
    config=marina.puzzle_config('match-4',level,False)
    moves=[{'action':move,'at_ms':i*200} for i,move in enumerate(route['actions'],1)]
    state=puzzle_engine.replay('catch',seed,config,0,moves)
    assert state['status']=='won'
    assert state['score']==route['expected_score']
    assert state['swaps_done']>=config['min_swaps']


def test_restaurant_serves_all_fifteen_orders():
    state=rules.start('merge',1,7,0);now=1000
    def produce(chain,tier):
        nonlocal now
        if tier==0:
            empty=state['board'].index(None)
            rules.move('merge',state,{'type':'produce','chain':chain},now,0)
            now+=500
            return empty
        left,right=produce(chain,tier-1),produce(chain,tier-1)
        rules.move('merge',state,{'type':'move','from':left,'to':right},now,0)
        return right
    for i,order in enumerate(rules.ORDERS,1):
        for chain,tier in order:produce(chain,tier)
        rules.move('merge',state,{'type':'serve'},now,0)
        assert state['done']==i
    assert state['phase']=='won' and state['score']==1500


def test_chef_completes_all_recipes_with_station_order_and_timing():
    state=rules.start('chef',1,9,0);now=1000
    rules.move('chef',state,{'type':'mode','mode':'timed'},now,0)
    for i,(_,stations) in enumerate(rules.MENU,1):
        for station in stations:
            rules.move('chef',state,{'type':'station','station':station},now,0)
            now+=1500
        assert state['done']==i
    assert state['phase']=='won' and state['combo']==15


@pytest.mark.parametrize('level',[1,2,3])
def test_all_river_maps_score_exact_targets_and_finish(level):
    state=rules.start('river',level,55,0)
    for tick in range(0,450,10):
        target=rules.targets(state['seed'],state['map'],tick)[-1]
        if 44<=target['x']<=55 and 62<=target['y']<=78:continue
        rules.move('river',state,{'type':'cast','x':target['x'],'y':target['y']},tick*100,0)
    rules.move('river',state,{'type':'finish'},45000,0)
    assert state['phase']=='won' and state['stars']==3 and state['best_chain']>=6
