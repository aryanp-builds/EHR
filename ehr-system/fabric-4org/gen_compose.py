"""Generate docker-compose.yaml for a 4-org (8-peer) + 1-orderer Fabric network."""
BASE = "/home/aryan/EHR/ehr-system/fabric-4org"
ORG_DOM = {1: "org1.example.com", 2: "org2.example.com",
           3: "org3.example.com", 4: "org4.example.com"}
# (org, peer_index, host_port, ops_port)
PEERS = [
    (1, 0, 7051, 9444), (1, 1, 7061, 9445),
    (2, 0, 9051, 9446), (2, 1, 9061, 9447),
    (3, 0, 11051, 9448), (3, 1, 11061, 9449),
    (4, 0, 13051, 9450), (4, 1, 13061, 9451),
]

def peer_service(org, idx, port, ops):
    dom = ORG_DOM[org]
    name = f"peer{idx}.{dom}"
    msp = f"organizations/peerOrganizations/{dom}"
    cc_port = port + 1  # internal chaincode listen port
    # gossip bootstrap to the other peer in the same org
    other = 1 - idx
    other_port = port + 10 if idx == 0 else port - 10
    return f"""
  {name}:
    container_name: {name}
    image: hyperledger/fabric-peer:2.5.9
    environment:
      - FABRIC_LOGGING_SPEC=INFO
      - CORE_PEER_TLS_ENABLED=true
      - CORE_PEER_TLS_CERT_FILE=/etc/hyperledger/fabric/tls/server.crt
      - CORE_PEER_TLS_KEY_FILE=/etc/hyperledger/fabric/tls/server.key
      - CORE_PEER_TLS_ROOTCERT_FILE=/etc/hyperledger/fabric/tls/ca.crt
      - CORE_PEER_ID={name}
      - CORE_PEER_ADDRESS={name}:{port}
      - CORE_PEER_LISTENADDRESS=0.0.0.0:{port}
      - CORE_PEER_CHAINCODEADDRESS={name}:{cc_port}
      - CORE_PEER_CHAINCODELISTENADDRESS=0.0.0.0:{cc_port}
      - CORE_PEER_GOSSIP_BOOTSTRAP=peer{other}.{dom}:{other_port}
      - CORE_PEER_GOSSIP_EXTERNALENDPOINT={name}:{port}
      - CORE_PEER_LOCALMSPID=Org{org}MSP
      - CORE_PEER_MSPCONFIGPATH=/etc/hyperledger/fabric/msp
      - CORE_LEDGER_STATE_STATEDATABASE=goleveldb
      - CORE_OPERATIONS_LISTENADDRESS=0.0.0.0:{ops}
      - CORE_METRICS_PROVIDER=disabled
      - CORE_PEER_GOSSIP_USELEADERELECTION=true
      - CORE_PEER_GOSSIP_ORGLEADER=false
      - CORE_PEER_PROFILE_ENABLED=false
    volumes:
      - {BASE}/{msp}/peers/{name}/msp:/etc/hyperledger/fabric/msp
      - {BASE}/{msp}/peers/{name}/tls:/etc/hyperledger/fabric/tls
      - ledger_p{idx}_o{org}:/var/hyperledger/production
    ports:
      - "{port}:{port}"
      - "{ops}:{ops}"
    networks: [fabric_4org]
    command: peer node start"""

orderer = f"""
  orderer.example.com:
    container_name: orderer.example.com
    image: hyperledger/fabric-orderer:2.5.9
    environment:
      - FABRIC_LOGGING_SPEC=INFO
      - ORDERER_GENERAL_LISTENADDRESS=0.0.0.0
      - ORDERER_GENERAL_LISTENPORT=7050
      - ORDERER_GENERAL_LOCALMSPID=OrdererMSP
      - ORDERER_GENERAL_LOCALMSPDIR=/var/hyperledger/orderer/msp
      - ORDERER_GENERAL_TLS_ENABLED=true
      - ORDERER_GENERAL_TLS_PRIVATEKEY=/var/hyperledger/orderer/tls/server.key
      - ORDERER_GENERAL_TLS_CERTIFICATE=/var/hyperledger/orderer/tls/server.crt
      - ORDERER_GENERAL_TLS_ROOTCAS=[/var/hyperledger/orderer/tls/ca.crt]
      - ORDERER_GENERAL_BOOTSTRAPMETHOD=none
      - ORDERER_CHANNELPARTICIPATION_ENABLED=true
      - ORDERER_ADMIN_TLS_ENABLED=true
      - ORDERER_ADMIN_TLS_CERTIFICATE=/var/hyperledger/orderer/tls/server.crt
      - ORDERER_ADMIN_TLS_PRIVATEKEY=/var/hyperledger/orderer/tls/server.key
      - ORDERER_ADMIN_TLS_ROOTCAS=[/var/hyperledger/orderer/tls/ca.crt]
      - ORDERER_ADMIN_TLS_CLIENTROOTCAS=[/var/hyperledger/orderer/tls/ca.crt]
      - ORDERER_ADMIN_LISTENADDRESS=0.0.0.0:7053
      - ORDERER_METRICS_PROVIDER=disabled
    volumes:
      - {BASE}/organizations/ordererOrganizations/example.com/orderers/orderer.example.com/msp:/var/hyperledger/orderer/msp
      - {BASE}/organizations/ordererOrganizations/example.com/orderers/orderer.example.com/tls:/var/hyperledger/orderer/tls
      - ledger_orderer:/var/hyperledger/production/orderer
    ports:
      - "7050:7050"
      - "7053:7053"
      - "9443:9443"
    networks: [fabric_4org]
    command: orderer"""

svcs = orderer + "".join(peer_service(*p) for p in PEERS)
# named volumes so the ledger survives container recreation
vol_names = ["ledger_orderer"] + [f"ledger_p{idx}_o{org}" for (org, idx, _p, _o) in PEERS]
vols = "\n".join(f"  {v}:" for v in vol_names)
compose = f"""networks:
  fabric_4org:
    name: fabric_4org

volumes:
{vols}

services:{svcs}
"""
open(f"{BASE}/docker-compose.yaml", "w").write(compose)
print("wrote docker-compose.yaml with 1 orderer +", len(PEERS), "peers")
