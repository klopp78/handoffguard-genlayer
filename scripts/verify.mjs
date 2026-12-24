// Read-only verification of the controlled, ASCII-only fixture run.
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
import {createClient,abi} from 'genlayer-js'
import {studionet} from 'genlayer-js/chains'
const config=JSON.parse(readFileSync('demo.json','utf8'))
const {address,transactions,publisher,consumer,rid,aid}=config
assert.notEqual(publisher,consumer)
assert.equal(studionet.id,61999)
const client=createClient({chain:studionet})
const read=(functionName,...args)=>client.readContract({address,functionName,args,transactionHashVariant:'latest-final'})
const sha=v=>createHash('sha256').update(v).digest('hex')
function pack(v){
  if(Array.isArray(v))return '['+v.map(pack).join(',')+']'
  if(v&&typeof v==='object')return '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+pack(v[k])).join(',')+'}'
  return JSON.stringify(v)
}
const digest=v=>sha(pack(v))
const norm=s=>s.replaceAll('\r\n','\n').trimEnd()
const code=norm(readFileSync('contracts/handoff_guard.py','utf8'))
assert.equal(norm(await client.getContractCode(address)),code)
assert.equal(await read('version'),'handoffguard.1')
console.log('Matched source',sha(code))
const file=name=>readFileSync('examples/'+name+'.txt','utf8')
const g=file('producer'),r=file('consumer'),build=sha(g),target=sha(r)
const guarantees=g.trim().split('\n').slice(1),requirements=r.trim().split('\n').slice(1)
const actions=[
 ['deploy',publisher,[]],
 ['publish',publisher,['text-export','-',build,JSON.stringify(guarantees)]],
 ['assess',consumer,[rid,target,JSON.stringify(requirements),'reader-001']],
 ['accept',consumer,[aid,target]],
 ['revoke',publisher,[rid]]
]
assert.equal(transactions.length,actions.length)
for(const [i,[method,actor,args]] of actions.entries()){
  const tx=await client.waitForTransactionReceipt({hash:transactions[i],waitUntil:'finalized',fullTransaction:true,retries:5,interval:8000})
  assert.equal(tx.statusName,'FINALIZED')
  assert.equal(tx.lifecycle.state,'finalized')
  assert.equal(tx.lifecycle.outcome,'accepted')
  assert.equal(tx.txExecutionResultName,'FINISHED_WITH_RETURN')
  assert.equal(BigInt(tx.fees.userValue),0n)
  assert.equal(tx.from_address.toLowerCase(),actor)
  if(i){
    assert.equal(tx.to_address.toLowerCase(),address.toLowerCase())
    const call=abi.calldata.decode(Uint8Array.from(tx.data.calldata.raw))
    assert.equal(call.get(''),method)
    assert.deepEqual(call.get('args'),args)
  }
  console.log(method,transactions[i])
}
const release=JSON.parse(await read('release',rid))
assert.equal(digest(['release.v1',release]),rid)
assert.deepEqual(release,{publisher,component:'text-export',parent:'-',build,guarantees,time:release.time})
assert.equal(digest(['review.v1',consumer,'reader-001']),aid)
const review=JSON.parse(await read('review',aid))
assert.deepEqual(review.bundle,{release,rid,consumer,target,requirements,nonce:'reader-001',expires:review.bundle.expires})
assert.deepEqual(review.comparison,{input:digest(review.bundle),reason:'compared',rows:[['covered',0],['covered',1]]})
assert.equal(review.verdict,'eligible')
const rec=JSON.parse(await read('receipt',aid))
assert.deepEqual(rec,{review:aid,review_hash:digest(review),consumer,target,dependency:rid,accepted_at:rec.accepted_at})
assert.ok(rec.accepted_at<review.bundle.expires)
assert.equal(await read('status',rid),'revoked')
assert.equal(await read('usable',aid),false)
console.log('Receipt retained, dependency revoked, usability disabled.')
