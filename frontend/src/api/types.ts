import type { components } from './schema'

type Schemas = components['schemas']

export type Game = Schemas['Game']
export type Store = Schemas['Store']
export type StoreProduct = Schemas['StoreProduct']
export type PurchaseOrder = Schemas['PurchaseOrder']
export type Operation = Schemas['Operation']
export type ActionResult = Schemas['ActionResult']
export type AcceptResult = Schemas['AcceptResult']
export type WithdrawalResult = Schemas['WithdrawalResult']
export type DaySummary = Schemas['DaySummary']
export type DayEvent = Schemas['DayEvent']
export type SimulationResult = Schemas['SimulationResult']
export type ReconcileReport = Schemas['ReconcileReport']
