"""In-memory synthetic review model. No Git, GitHub, external writes, or publishing."""
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from validate_bundle import validate

class Denied(Exception):
    """Proposed action is disallowed in this demonstration."""

@dataclass(frozen=True)
class Actor:
    name: str
    role: str

@dataclass
class Change:
    name: str
    author: Actor
    bundle: dict
    revision: int = 1
    state: str = 'open'
    validation_revision: int | None = None
    validation_passed: bool = False
    owner_signoff_revision: int | None = None
    approvals: set[str] = field(default_factory=set)
    objections: set[str] = field(default_factory=set)
    log: list[dict] = field(default_factory=list)

    def __post_init__(self):
        if self.author.role not in {'contributor','trusted_reviewer','owner'}:
            raise Denied('Role may not propose changes in this model')
        if self.bundle.get('fixture_only') is not True:
            raise Denied('Simulation accepts synthetic fixtures only')
        self.bundle=deepcopy(self.bundle)
        self.record('propose',self.author.name)

    def record(self,event,actor,reason=None):
        self.log.append({'event':event,'actor':actor,'revision':self.revision,**({'reason':reason} if reason else {})})
    def ensure_open(self):
        if self.state!='open':
            raise Denied(f'Proposal is {self.state}')
    def check(self,root:Path):
        self.ensure_open()
        issues=validate(self.bundle,root)
        self.validation_revision=self.revision
        self.validation_passed=not issues
        self.record('check','local validation', 'pass' if not issues else ','.join(x[0] for x in issues))
        return issues
    def revise(self,actor:Actor,bundle:dict):
        self.ensure_open()
        if actor!=self.author:
            raise Denied('Only the author may revise this simulated proposal')
        if bundle.get('fixture_only') is not True:
            raise Denied('Simulation accepts synthetic fixtures only')
        self.bundle=deepcopy(bundle)
        self.revision+=1
        self.validation_revision=None
        self.validation_passed=False
        self.owner_signoff_revision=None
        self.approvals.clear()
        self.objections.clear()
        self.record('revise',actor.name)
    def review(self,actor:Actor,decision:str,reason:str):
        self.ensure_open()
        if actor.role!='trusted_reviewer':
            raise Denied('Only designated trusted reviewer counts toward technical approval')
        if actor.name==self.author.name:
            raise Denied('Author self-review cannot count')
        if not reason.strip() or decision not in ('approve','object'):
            raise Denied('Reasoned review required')
        if decision=='approve':
            self.objections.discard(actor.name)
            self.approvals.add(actor.name)
        else:
            self.approvals.discard(actor.name)
            self.objections.add(actor.name)
        # A substantive new objection invalidates owner signoff.
        self.owner_signoff_revision=None
        self.record(decision,actor.name,reason)
    def signoff(self,actor:Actor,reason:str):
        self.ensure_open()
        if actor.role!='owner' or not reason.strip():
            raise Denied('Explicit editorial owner signoff with reason required')
        self.owner_signoff_revision=self.revision
        self.record('owner-signoff',actor.name,reason)
    def reject(self,actor:Actor,reason:str):
        self.ensure_open()
        if actor.role!='owner' or not reason.strip():
            raise Denied('Owner reasoned rejection required')
        self.state='rejected';self.record('reject',actor.name,reason)
    def withdraw(self,actor:Actor,reason:str):
        self.ensure_open()
        if actor!=self.author or not reason.strip():
            raise Denied('Author reasoned withdrawal required')
        self.state='withdrawn';self.record('withdraw',actor.name,reason)
    def merge_simulated(self,actor:Actor,phase:int):
        self.ensure_open()
        if phase not in (1,2):raise Denied('Unknown governance phase')
        if actor.role!='owner':
            raise Denied('Only owner may merge in this initial model')
        if not self.validation_passed or self.validation_revision!=self.revision:
            raise Denied('Current revision must pass validation')
        if self.owner_signoff_revision!=self.revision:
            raise Denied('Current revision lacks owner signoff')
        if self.objections:
            raise Denied('Unresolved objection; escalate to human review or revise')
        if phase==2 and len(self.approvals)<2:
            raise Denied('Two distinct independent trusted reviewer approvals required')
        if self.bundle.get('fixture_only') is not True:
            raise Denied('Not synthetic')
        self.state='merged-simulated'
        self.record('merge-simulated',actor.name,f'phase {phase}; no real Git branch or publication')
    def release_gate(self,root:Path):
        # A synthetic merge is not a real release. Offline schema release check must reject it.
        return validate(self.bundle,root,release=True)
