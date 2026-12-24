from pathlib import Path
import datetime
import hashlib
import json
import pytest
from gltest.direct import VMContext, deploy_contract

ROOT = Path(__file__).resolve().parents[1]
P, C, X = ['0x' + ch * 40 for ch in '123']
BASE = 1798000000
H, D = [hashlib.sha256((ROOT / 'examples' / (s+'.txt')).read_bytes()).hexdigest()
        for s in ('producer','consumer')]
G, R = [json.dumps((ROOT / 'examples' / (s+'.txt')).read_text().splitlines()[1:])
        for s in ('producer','consumer')]
OK = [['covered',0],['covered',1]]


def digest(v):
    return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def sender(vm, address):
    from genlayer import Address
    vm.sender = Address(address)


def warp(vm, offset):
    import genlayer as gl
    value = datetime.datetime.fromtimestamp(BASE+offset,datetime.timezone.utc).isoformat()
    vm.warp(value)
    gl.message.datetime = value


@pytest.fixture
def env():
    vm = VMContext()
    with vm.activate():
        c = deploy_contract(ROOT/'contracts/handoff_guard.py',vm)
        sender(vm,P)
        warp(vm,0)
        rid = c.publish('text-export','-',H,G)
        assert rid == c.current(P,'text-export')
        assert rid == digest(['release.v1',json.loads(c.release(rid))])
        sender(vm,C)
        yield vm,c,rid


def assess(env, rows=OK):
    vm,c,rid = env
    vm.clear_mocks()
    vm.mock_llm('HANDOFF_V1',json.dumps(json.dumps({"rows":rows})))
    aid = c.assess(rid,D,R,'reader-001')
    assert aid == digest(['review.v1',C,'reader-001'])
    return aid


def test_handoff(env):
    vm,c,rid = env
    aid = assess(env)
    data = json.loads(c.review(aid))
    assert data['verdict']=='eligible' and vm.run_validator()
    assert data['comparison']['input']==digest(data['bundle'])
    assert not c.usable(aid)
    assert c.accept(aid,D)==digest(json.loads(c.receipt(aid)))
    assert c.usable(aid)
    with pytest.raises(Exception):
        c.accept(aid,D)
    assert json.loads(c.events(0))[0]==['accepted',aid,BASE]
    assert json.loads(c.events(2))==[['published',rid,BASE]]
    assert json.loads(c.events(3))==[]


@pytest.mark.parametrize('field,value',[
    ('input','0'*64),('reason','other'),('rows',[['covered',1],['covered',0]]),
    ('rows',[['conflict',0],['covered',1]]),('extra',True)])
def test_validator_rejects(env,field,value):
    vm,c,rid = env
    result=json.loads(c.review(assess(env)))['comparison']
    result[field]=value
    assert not vm.run_validator(leader_result=json.dumps(result,sort_keys=True,separators=(',',':')))


@pytest.mark.parametrize('rows',[
    [], [['covered',0]], [['covered',0],['unknown',-1]], [['covered',0],['unknown',0]],
    [['covered',True],['covered',1]], [['covered',-1],['covered',1]],
    [['covered',2],['covered',1]], [['pass',0],['covered',1]], 'invalid', None])
def test_fail_closed(env,rows):
    vm,c,rid=env
    aid=assess(env,rows)
    assert json.loads(c.review(aid))['verdict']=='inconclusive'
    with pytest.raises(Exception):
        c.accept(aid,D)


def test_blocked(env):
    vm,c,rid=env
    aid=assess(env,[['conflict',0],['unknown',-1]])
    assert json.loads(c.review(aid))['verdict']=='blocked'
    with pytest.raises(Exception):
        c.accept(aid,D)


@pytest.mark.parametrize('retire',['revoke','rotate'])
@pytest.mark.parametrize('used',[True,False])
def test_retirement(env,retire,used):
    vm,c,rid=env
    aid=assess(env)
    if used:
        c.accept(aid,D)
    before=c.receipt(aid)
    sender(vm,P)
    if retire=='revoke':
        c.revoke(rid)
    new=c.publish('text-export',rid,H,G)
    assert new!=rid
    assert c.status(rid)==('revoked' if retire=='revoke' else 'superseded')
    assert c.status(new)=='current'
    assert not c.usable(aid) and before==c.receipt(aid)
    sender(vm,C)
    with pytest.raises(Exception):
        c.accept(aid,D)
    with pytest.raises(Exception):
        c.assess(rid,D,R,'another')


def test_permissions_and_nonce(env):
    vm,c,rid=env
    aid=assess(env)
    with pytest.raises(Exception):
        c.assess(rid,D,R,'reader-001')
    with pytest.raises(Exception):
        c.accept(aid,H)
    sender(vm,X)
    with pytest.raises(Exception):
        c.accept(aid,D)
    with pytest.raises(Exception):
        c.revoke(rid)
    with pytest.raises(Exception):
        c.publish('text-export',rid,H,G)
    sender(vm,P)
    with pytest.raises(Exception):
        c.assess(rid,D,R,'mine')
    with pytest.raises(Exception):
        c.publish('text-export','-',H,G)


def test_exact_expiry(env):
    vm,c,rid=env
    aid=assess(env)
    warp(vm,86400)
    with pytest.raises(Exception):
        c.accept(aid,D)


@pytest.mark.parametrize('h,g',[('0'*64,G),('A'*64,G),(H,'[]'),(H,'{}'),(H,'[123]'),
    (H,json.dumps(['A sufficiently long clause']*2)),(H,json.dumps(['a'*321]))])
def test_validation(env,h,g):
    vm,c,rid=env
    sender(vm,P)
    with pytest.raises(Exception):
        c.publish('text-export',rid,h,g)
    assert c.status(rid)=='current'
