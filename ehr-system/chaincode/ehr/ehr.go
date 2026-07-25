// Package main implements the EHR access-control chaincode for Hyperledger
// Fabric, matching the on-chain model of Guo et al., "A Hybrid Blockchain-Edge
// Architecture for EHR Management" (IEEE TNSM 2023).
//
// It stores EHR *address* records (IPFS CIDs + access policy), XACML-style ACL
// rules, and an immutable access-event log. The ABSA signature verification is
// performed off-chain by the verifier (BLS pairings are not suited to
// deterministic chaincode execution); the chaincode receives the verified
// boolean plus the requester's attribute context, enforces the ACL, and records
// the decision as a permanent transaction -- exactly the "ABSA verification ->
// Check ACL Rules -> Save AC Log -> return one-time URL" flow of Fig. 6.
package main

import (
	"encoding/json"
	"fmt"
	"os"
	"time"

	"github.com/hyperledger/fabric-chaincode-go/shim"
	"github.com/hyperledger/fabric-contract-api-go/contractapi"
)

const (
	ehrPrefix     = "EHR:"
	rulePrefix    = "RULE:"
	eventPrefix   = "EVENT:"
	consentPrefix = "CONSENT:"
)

// EHRRecord is a patient's on-chain EHR address entry.
type EHRRecord struct {
	DocType    string `json:"docType"`
	EHRID      string `json:"ehr_id"`
	PatientGID string `json:"patient_gid"`
	CID        string `json:"cid"`
	Policy     string `json:"policy"`
	Created    int64  `json:"created"`
}

// Condition is a single (key op value) predicate.
type Condition struct {
	Key   string `json:"key"`
	Op    string `json:"op"`
	Value string `json:"value"`
}

// ACLRule is an XACML-style access-control rule.
type ACLRule struct {
	DocType     string      `json:"docType"`
	RuleID      string      `json:"rule_id"`
	Description string      `json:"description"`
	Subject     string      `json:"subject"`
	Operation   string      `json:"operation"`
	ObjectID    string      `json:"object_id"`
	Conditions  []Condition `json:"conditions"`
	Action      string      `json:"action"`
}

// AccessEvent is an immutable access-control log entry.
type AccessEvent struct {
	DocType      string `json:"docType"`
	EventID      string `json:"event_id"`
	Timestamp    int64  `json:"timestamp"`
	Requester    string `json:"requester"`
	EHRID        string `json:"ehr_id"`
	Operation    string `json:"operation"`
	Decision     string `json:"decision"`
	ABSAVerified bool   `json:"absa_verified"`
	Reason       string `json:"reason"`
	CID          string `json:"cid"`
}

// Consent is a patient's explicit, revocable authorization for one requester.
// Access is completely consent-based: RequestAccess denies unless an active
// Consent exists for the exact (ehr_id, requester, operation). Only the data
// owner (patient_gid) may grant or revoke it.
type Consent struct {
	DocType    string `json:"docType"`
	EHRID      string `json:"ehr_id"`
	Requester  string `json:"requester"`
	Operation  string `json:"operation"`
	GranterGID string `json:"granter_gid"`
	Granted    bool   `json:"granted"`
	ExpiresAt  int64  `json:"expires_at"`
	Updated    int64  `json:"updated"`
}

// SmartContract provides the EHR access-control functions.
type SmartContract struct {
	contractapi.Contract
}

// RegisterEHR records a patient's EHR address and access policy.
func (s *SmartContract) RegisterEHR(ctx contractapi.TransactionContextInterface,
	ehrID, patientGID, cid, policy string) error {
	rec := EHRRecord{
		DocType: "ehr", EHRID: ehrID, PatientGID: patientGID,
		CID: cid, Policy: policy, Created: time.Now().Unix(),
	}
	b, _ := json.Marshal(rec)
	return ctx.GetStub().PutState(ehrPrefix+ehrID, b)
}

// AddACLRule stores an ACL rule.
func (s *SmartContract) AddACLRule(ctx contractapi.TransactionContextInterface,
	ruleJSON string) error {
	var rule ACLRule
	if err := json.Unmarshal([]byte(ruleJSON), &rule); err != nil {
		return fmt.Errorf("invalid rule JSON: %v", err)
	}
	rule.DocType = "rule"
	b, _ := json.Marshal(rule)
	return ctx.GetStub().PutState(rulePrefix+rule.RuleID, b)
}

// GetEHR returns an EHR address record.
func (s *SmartContract) GetEHR(ctx contractapi.TransactionContextInterface,
	ehrID string) (*EHRRecord, error) {
	b, err := ctx.GetStub().GetState(ehrPrefix + ehrID)
	if err != nil || b == nil {
		return nil, fmt.Errorf("EHR %s not found", ehrID)
	}
	var rec EHRRecord
	_ = json.Unmarshal(b, &rec)
	return &rec, nil
}

// --- Patient consent (owner-controlled, mandatory) -------------------------
func consentKey(ehrID, requester, operation string) string {
	return consentPrefix + ehrID + "|" + requester + "|" + operation
}

// grantOrRevoke is shared by GrantConsent/RevokeConsent; it enforces that only
// the EHR's registered patient may set consent.
func (s *SmartContract) grantOrRevoke(ctx contractapi.TransactionContextInterface,
	ehrID, requester, operation, granterGID string, granted bool, expiresAt int64) (*Consent, error) {
	rec, err := s.GetEHR(ctx, ehrID)
	if err != nil {
		return nil, err
	}
	if granterGID != rec.PatientGID {
		return nil, fmt.Errorf("only the data owner (patient) may grant/revoke consent")
	}
	c := Consent{
		DocType: "consent", EHRID: ehrID, Requester: requester, Operation: operation,
		GranterGID: granterGID, Granted: granted, ExpiresAt: expiresAt,
		Updated: time.Now().Unix(),
	}
	b, _ := json.Marshal(c)
	if err := ctx.GetStub().PutState(consentKey(ehrID, requester, operation), b); err != nil {
		return nil, err
	}
	return &c, nil
}

// GrantConsent lets the patient authorize a specific requester for an operation.
func (s *SmartContract) GrantConsent(ctx contractapi.TransactionContextInterface,
	ehrID, requester, operation, granterGID string, expiresAt int64) (*Consent, error) {
	return s.grantOrRevoke(ctx, ehrID, requester, operation, granterGID, true, expiresAt)
}

// RevokeConsent lets the patient withdraw a previously granted authorization.
func (s *SmartContract) RevokeConsent(ctx contractapi.TransactionContextInterface,
	ehrID, requester, operation, granterGID string) (*Consent, error) {
	return s.grantOrRevoke(ctx, ehrID, requester, operation, granterGID, false, 0)
}

// GetConsent returns the consent record (a not-granted record if none exists).
func (s *SmartContract) GetConsent(ctx contractapi.TransactionContextInterface,
	ehrID, requester, operation string) (*Consent, error) {
	c, err := s.getConsentRecord(ctx, ehrID, requester, operation)
	if err != nil {
		return nil, err
	}
	if c == nil {
		return &Consent{DocType: "consent", EHRID: ehrID, Requester: requester,
			Operation: operation, Granted: false}, nil
	}
	return c, nil
}

func (s *SmartContract) getConsentRecord(ctx contractapi.TransactionContextInterface,
	ehrID, requester, operation string) (*Consent, error) {
	b, err := ctx.GetStub().GetState(consentKey(ehrID, requester, operation))
	if err != nil {
		return nil, err
	}
	if b == nil {
		return nil, nil
	}
	var c Consent
	_ = json.Unmarshal(b, &c)
	return &c, nil
}

func consentActive(c *Consent, now int64) (bool, string) {
	if c == nil {
		return false, "no patient consent on record"
	}
	if !c.Granted {
		return false, "patient consent revoked"
	}
	if c.ExpiresAt != 0 && now >= c.ExpiresAt {
		return false, "patient consent expired"
	}
	return true, "patient consent active"
}

func evalCondition(c Condition, ctxMap map[string]string) bool {
	actual, ok := ctxMap[c.Key]
	if !ok {
		return false
	}
	switch c.Op {
	case "==":
		return actual == c.Value
	case "!=":
		return actual != c.Value
	}
	return false
}

func (s *SmartContract) allRules(ctx contractapi.TransactionContextInterface) ([]ACLRule, error) {
	it, err := ctx.GetStub().GetStateByRange(rulePrefix, rulePrefix+"~")
	if err != nil {
		return nil, err
	}
	defer it.Close()
	var rules []ACLRule
	for it.HasNext() {
		kv, _ := it.Next()
		var r ACLRule
		if json.Unmarshal(kv.Value, &r) == nil {
			rules = append(rules, r)
		}
	}
	return rules, nil
}

// RequestAccess evaluates ABSA + ACL, records an access event, and (on ALLOW)
// returns the EHR CID. requestCtxJSON is a JSON object of requester attributes.
func (s *SmartContract) RequestAccess(ctx contractapi.TransactionContextInterface,
	requester, ehrID, operation string, absaVerified bool, requestCtxJSON string) (*AccessEvent, error) {

	var reqCtx map[string]string
	if err := json.Unmarshal([]byte(requestCtxJSON), &reqCtx); err != nil {
		reqCtx = map[string]string{}
	}
	if absaVerified {
		reqCtx["threshold_met"] = "true"
	} else {
		reqCtx["threshold_met"] = "false"
	}

	decision, reason, cid := "DENY", "", ""
	rec, err := s.GetEHR(ctx, ehrID)
	switch {
	case err != nil:
		reason = "unknown EHR id"
	case !absaVerified:
		reason = "ABSA verification failed"
	default:
		// Mandatory patient-consent gate BEFORE any ACL evaluation: no active
		// consent from the data owner -> deny, regardless of attributes/ACL.
		consent, _ := s.getConsentRecord(ctx, ehrID, requester, operation)
		if active, creason := consentActive(consent, time.Now().Unix()); !active {
			reason = creason
			break
		}
		rules, _ := s.allRules(ctx)
		allowedBy := ""
		applicable := 0
		for _, r := range rules {
			if r.Operation != operation || (r.ObjectID != ehrID && r.ObjectID != "*") {
				continue
			}
			applicable++
			ok := true
			for _, c := range r.Conditions {
				if !evalCondition(c, reqCtx) {
					ok = false
					break
				}
			}
			if ok {
				if r.Action == "DENY" {
					decision, reason = "DENY", "explicit DENY by "+r.RuleID
					allowedBy = ""
					break
				}
				allowedBy = r.RuleID
			}
		}
		if applicable == 0 {
			reason = "no applicable ACL rule"
		} else if allowedBy != "" {
			decision, reason = "ALLOW", "allowed by "+allowedBy
			cid = rec.CID
		} else if reason == "" {
			reason = "no rule conditions satisfied"
		}
	}

	txID := ctx.GetStub().GetTxID()
	event := AccessEvent{
		DocType: "event", EventID: txID, Timestamp: time.Now().Unix(),
		Requester: requester, EHRID: ehrID, Operation: operation,
		Decision: decision, ABSAVerified: absaVerified, Reason: reason, CID: cid,
	}
	b, _ := json.Marshal(event)
	if err := ctx.GetStub().PutState(eventPrefix+txID, b); err != nil {
		return nil, err
	}
	return &event, nil
}

// GetAccessLog returns all access events (optionally filtered by ehrID; pass "*").
func (s *SmartContract) GetAccessLog(ctx contractapi.TransactionContextInterface,
	ehrID string) ([]AccessEvent, error) {
	it, err := ctx.GetStub().GetStateByRange(eventPrefix, eventPrefix+"~")
	if err != nil {
		return nil, err
	}
	defer it.Close()
	var events []AccessEvent
	for it.HasNext() {
		kv, _ := it.Next()
		var e AccessEvent
		if json.Unmarshal(kv.Value, &e) == nil {
			if ehrID == "*" || e.EHRID == ehrID {
				events = append(events, e)
			}
		}
	}
	return events, nil
}

func main() {
	cc, err := contractapi.NewChaincode(&SmartContract{})
	if err != nil {
		panic(fmt.Sprintf("error creating EHR chaincode: %v", err))
	}

	// Chaincode-as-a-Service (CCAAS): when CHAINCODE_SERVER_ADDRESS is set, run
	// as a standalone gRPC server the peer dials into (avoids the peer building
	// a chaincode image via the Docker daemon). Otherwise use the traditional
	// peer-managed mode.
	if addr := os.Getenv("CHAINCODE_SERVER_ADDRESS"); addr != "" {
		server := &shim.ChaincodeServer{
			CCID:     os.Getenv("CHAINCODE_ID"),
			Address:  addr,
			CC:       cc,
			TLSProps: shim.TLSProperties{Disabled: true},
		}
		if err := server.Start(); err != nil {
			panic(fmt.Sprintf("error starting EHR chaincode server: %v", err))
		}
		return
	}

	if err := cc.Start(); err != nil {
		panic(fmt.Sprintf("error starting EHR chaincode: %v", err))
	}
}
