import test from 'node:test'
import assert from 'node:assert/strict'
import { unpack } from '../src/lyon.js'
import data from '../src/map/night-survey.js'
import { nightSurvey } from '../src/night-survey.js'

test('Night observations survive compression on both sides of the city origin',()=>{
  const values=unpack(data)
  let key=0, east=false, west=false
  const colours=new Set(), levels=new Set()
  // The PCRS pass raised coverage from 5,671 to 16,794 stable lamp heads.
  // Budget the base64 data per observation as well as the entire layer.
  const count=values.length/2
  assert.ok(Number.isInteger(count) && count>10000)
  assert.ok(data.length/count<=5.25)
  assert.ok(data.length<=85000)
  for(let i=0;i<values.length;i+=2){
    assert.ok(!i || values[i]>0)
    key+=values[i]
    const x=Math.round(key/16384), z=key-x*16384
    east ||= x>0
    west ||= x<0
    const light=nightSurvey(x,z)
    assert.ok(Number.isInteger(light.color))
    assert.ok(light.intensity>=.75 && light.intensity<=1.25)
    assert.equal(light.intensity,.76+.06*(values[i+1]%9))
    colours.add(light.color)
    levels.add(light.intensity)
  }
  assert.ok(east && west)
  assert.equal(colours.size,6)
  assert.equal(levels.size,9)
})

test('Unobserved night lighting is left to the renderer',()=>{
  assert.equal(nightSurvey(-10000,0),undefined)
  assert.equal(nightSurvey(0,10000),undefined)
  const [first]=unpack(data)
  const x=Math.round(first/16384),z=first-x*16384
  assert.ok(nightSurvey(x-2.3,z))
  assert.equal(nightSurvey(x-5,z),undefined)
})
