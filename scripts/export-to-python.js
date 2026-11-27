// Copies deployed addresses (from Ignition) and ABIs (from artifacts) into ./python
const fs = require("fs");
const path = require("path");

const chainId = process.argv[2] || "31337";
const root = path.join(__dirname, "..");
const deployed = path.join(root, "ignition", "deployments", `chain-${chainId}`, "deployed_addresses.json");
const addrs = JSON.parse(fs.readFileSync(deployed, "utf8"));

const addresses = {
  chainId: Number(chainId),
  PayoutManager: addrs["MarketplaceModule#PayoutManager"],
  ServiceMarketplace: addrs["MarketplaceModule#ServiceMarketplace"],
};
fs.writeFileSync(path.join(root, "python", "addresses.json"), JSON.stringify(addresses, null, 2));

const abiDir = path.join(root, "python", "abi");
fs.mkdirSync(abiDir, { recursive: true });
for (const name of ["PayoutManager", "ServiceMarketplace"]) {
  const art = JSON.parse(fs.readFileSync(path.join(root, "artifacts", "contracts", `${name}.sol`, `${name}.json`), "utf8"));
  fs.writeFileSync(path.join(abiDir, `${name}.json`), JSON.stringify(art.abi, null, 2));
}
console.log("Exported:", addresses);
