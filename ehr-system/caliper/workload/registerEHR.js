'use strict';

// Caliper workload: submit RegisterEHR write transactions to the `ehr`
// chaincode. Each tx uses a unique EHR id so nothing collides across
// workers/rounds. Signature: RegisterEHR(ehr_id, patient_gid, cid, policy).
const { WorkloadModuleBase } = require('@hyperledger/caliper-core');

const POLICY = '(Doctor or Nurse) and Floor in 2-5';

class RegisterEHRWorkload extends WorkloadModuleBase {
    constructor() {
        super();
        this.txIndex = 0;
    }

    async submitTransaction() {
        this.txIndex++;
        const id = `bench_${this.workerIndex}_${this.roundIndex}_${this.txIndex}_${Date.now()}`;
        const request = {
            contractId: 'ehr',
            contractFunction: 'RegisterEHR',
            contractArguments: [id, `gid_${id}`, `cid_${id}`, POLICY],
            invokerIdentity: 'User1',
            readOnly: false,
        };
        await this.sutAdapter.sendRequests(request);
    }
}

function createWorkloadModule() {
    return new RegisterEHRWorkload();
}

module.exports.createWorkloadModule = createWorkloadModule;
