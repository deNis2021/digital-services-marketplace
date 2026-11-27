const { expect } = require("chai");
const { ethers } = require("hardhat");
const { time } = require("@nomicfoundation/hardhat-network-helpers");

describe("Based aaah 67 Market", function () {
  let owner, client, provider, other, pm, mp;
  const price = ethers.parseEther("1");
  const DAY = 86400;

  beforeEach(async () => {
    [owner, client, provider, other] = await ethers.getSigners();
    pm = await (await ethers.getContractFactory("PayoutManager")).deploy(250);
    mp = await (await ethers.getContractFactory("ServiceMarketplace")).deploy(await pm.getAddress());
    await pm.setMarketplace(await mp.getAddress());
    await mp.connect(client).createOrder(provider.address, "Logo design", price, DAY);
  });

  it("links contracts and creates an order", async () => {
    expect(await pm.marketplace()).to.equal(await mp.getAddress());
    const o = await mp.getOrder(1);
    expect(o.client).to.equal(client.address);
    expect(o.status).to.equal(0n);
  });

  it("rejects wrong payment amount and non-client", async () => {
    await expect(mp.connect(client).payOrder(1, { value: 1 })).to.be.revertedWith("Marketplace: wrong amount");
    await expect(mp.connect(other).payOrder(1, { value: price })).to.be.revertedWith("Marketplace: not client");
  });

  it("escrows payment into PayoutManager", async () => {
    await expect(mp.connect(client).payOrder(1, { value: price })).to.emit(pm, "Deposited");
    expect(await ethers.provider.getBalance(await pm.getAddress())).to.equal(price);
    expect(await pm.totalEscrowed()).to.equal(price);
  });

  it("full flow: pay -> deliver -> confirm pays provider minus fee", async () => {
    await mp.connect(client).payOrder(1, { value: price });
    await mp.connect(provider).markDelivered(1);
    const before = await ethers.provider.getBalance(provider.address);
    await mp.connect(client).confirmDelivery(1);
    const after = await ethers.provider.getBalance(provider.address);
    const fee = (price * 250n) / 10000n;
    expect(after - before).to.equal(price - fee);
    expect(await pm.collectedFees()).to.equal(fee);
    expect((await mp.getOrder(1)).status).to.equal(3n);
  });

  it("provider can refund client in full", async () => {
    await mp.connect(client).payOrder(1, { value: price });
    await expect(mp.connect(provider).refundOrder(1)).to.changeEtherBalance(client, price);
  });

  it("client can refund only after deadline", async () => {
    await mp.connect(client).payOrder(1, { value: price });
    await expect(mp.connect(client).refundOrder(1)).to.be.revertedWith("Marketplace: deadline not passed");
    await time.increase(DAY + 1);
    await expect(mp.connect(client).refundOrder(1)).to.changeEtherBalance(client, price);
  });

  it("owner resolves disputes", async () => {
    await mp.connect(client).payOrder(1, { value: price });
    await mp.connect(client).openDispute(1);
    await expect(mp.connect(other).resolveDispute(1, true)).to.be.revertedWith("Marketplace: not owner");
    await expect(mp.resolveDispute(1, false)).to.changeEtherBalance(client, price);
  });

  it("cannot move funds directly in PayoutManager", async () => {
    await expect(pm.connect(other).refundClient(1)).to.be.revertedWith("PayoutManager: not marketplace");
  });

  it("owner withdraws fees", async () => {
    await mp.connect(client).payOrder(1, { value: price });
    await mp.connect(provider).markDelivered(1);
    await mp.connect(client).confirmDelivery(1);
    const fee = (price * 250n) / 10000n;
    await expect(pm.withdrawFees(other.address)).to.changeEtherBalance(other, fee);
  });

  it("client can cancel unpaid order", async () => {
    await mp.connect(client).cancelOrder(1);
    expect((await mp.getOrder(1)).status).to.equal(5n);
  });
});
