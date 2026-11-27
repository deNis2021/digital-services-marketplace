const { buildModule } = require("@nomicfoundation/hardhat-ignition/modules");

module.exports = buildModule("MarketplaceModule", (m) => {

  const feeBps = m.getParameter("feeBps", 250);
  const payoutManager = m.contract("PayoutManager", [feeBps]);
  const marketplace = m.contract("ServiceMarketplace", [payoutManager]);

  m.call(payoutManager, "setMarketplace", [marketplace]);

  return { payoutManager, marketplace };
});
