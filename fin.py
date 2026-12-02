from collections import deque

Single=0
Married=1

# from 1871 thru 2024 from https://www.multpl.com/inflation-adjusted-s-p-500/table/by-year
# note: this is a price index, so it excludes dividends (see dividendYield)
SandP_InflationCorrectedReturns_Since1871=[
    4948.65,4205.59,5167.98,4607.21,4036.85,3290.63,3575.46,2976.21,2572.57,
    2756.84,2474.87,2042.21,1822.76,1850.18,1647.21,1302.29,2075.01,2235.07,
    2048.49,1968.01,1942.60,1566.22,2045.24,2423.13,2682.87,2414.47,1893.76,
    1529.89,1264.14,983.34,1027.74,969.56,957.11,768.19,847.71,748.66,687.78,755.61,
    603.46,516.70,518.75,468.71,395.15,485.63,452.82,463.76,458.72,563.66,553.41,
    442.42,655.18,882.92,798.43,746.21,758.96,910.18,885.38,815.42,932.23,876.85,785.95,
    679.86,731.38,636.62,629.16,609.27,456.74,522.89,523.33,423.56,300.67,312.66,289.98,
    265.27,228.18,203.31,198.78,224.73,314.53,240.75,216.34,189.66,180.69,237.69,281.10,
    283.63,253.02,396.30,316.75,216.30,253.66,174.60,184.38,319.27,403.31,461.83,321.89,
    243.25,224.50,194.28,162.14,168.29,137.22,118.88,145.34,151.13,163.60,259.84,284.99,
    235.27,265.89,301.46,317.32,319.05,323.45,321.94,251.28,343.16,370.18,316.17,256.29,
    310.33,326.52,291.30,245.29,285.72,232.77,207.20,203.67,205.49,200.34,225.59,238.79,
    197.12,224.58,208.33,201.53,221.85,206.74,162.67,178.28,184.75,184.74,208.75,162.49,
    137.35,111.86,103.08,130.58,125.30,119.67,125.45,122.05,113.20]
SandP_InflationCorrectedReturns_Since1871.reverse()

# IRS Uniform Lifetime Table (2022+), used for RMDs
RMDTable = {73:26.5, 74:25.5, 75:24.6, 76:23.7, 77:22.9, 78:22.0, 79:21.1,
            80:20.2, 81:19.4, 82:18.5, 83:17.7, 84:16.8, 85:16.0, 86:15.2,
            87:14.4, 88:13.7, 89:12.9, 90:12.2, 91:11.5, 92:10.8, 93:10.1,
            94:9.5,  95:8.9,  96:8.4,  97:7.8,  98:7.3,  99:6.8,  100:6.4,
            101:6.0, 102:5.6, 103:5.2, 104:4.9, 105:4.6, 106:4.3, 107:4.1,
            108:3.9, 109:3.7, 110:3.5, 111:3.4, 112:3.3, 113:3.1, 114:3.0,
            115:2.9, 116:2.8, 117:2.7, 118:2.5, 119:2.3, 120:2.0} # 120+ is 2.0

# all dollar amounts are in kilobucks.  because market returns are
# inflation-corrected, the (inflation-indexed) tax tables are treated as
# constant in real terms.  2025 values unless noted.
class FedTax:
    # tax calculation requires brackets/rates in descending order
    brackets = ((626.350,250.525,197.300,103.350,48.475,11.925,0), # single
                (751.600,501.050,394.600,206.700,96.950,23.850,0)) # married
    rates = (0.37,0.35,0.32,0.24,0.22,0.12,0.10)
    deduction=(15.75,31.5) # single/married
    deduction65=(2.0,1.6)  # additional deduction per person 65+, single/married
    niitThreshold=(200,250) # not inflation-indexed

class StateTax: # for california (2024 values)
    # tax calculation requires brackets/rates in descending order
    brackets = ((721.315,432.788,360.660,70.607,55.867,40.246,25.500,10.757,0),
                (1442.629,865.575,721.319,141.213,111.733,80.491,50.999,21.513,0))
    rates = (0.123,0.113,0.103,0.093,0.08,0.06,0.04,0.02,0.01)
    deduction = (5.54,11.08) # single/married
    mentalHealthThreshold = 1000 # extra 1% above this, any filing status

SocsecWageCap = 176.1
MedicareAge = 65
CapitalLossLimit = 3 # max net capital loss deductible against ordinary income
# per-person annual health cost for retirees not yet on medicare (unsubsidized
# ACA plan), used if the model doesn't specify preMedicareHealth
PreMedicareHealthDefault = 12

class Person:
    def __init__(self, dictionary):
        for k, v in dictionary.items():
            setattr(self, k, v)

class Model:
    def __init__(self, dictionary):
        for k, v in dictionary.items():
            setattr(self, k, v)
    def alive(self):
        return len(self.people)
    def newYear(self):
        self.year+=1
        for p in self.people: p.age+=1
        dead = [p for p in self.people if p.age>=p.deathAge]
        # modify in place: Balances holds a reference to this list
        self.people[:] = [p for p in self.people if p.age<p.deathAge]
        # survivor keeps the larger of the two social security benefits
        for d in dead:
            for p in self.people:
                p.socsecIncome = max(p.socsecIncome,d.socsecIncome)

class Balances:
    def __init__(self,model):
        self.model = model
        self.taxable = model.taxableStart
        # cost basis of the taxable account (default: no unrealized gains)
        self.taxableBasis = getattr(model,'taxableBasisStart',model.taxableStart)
        self.pretax = model.pretaxStart
        self.roth = model.rothStart
        self.people = model.people
        # dividends are only added to historical returns (which exclude them).
        # marketReturnAvg is assumed to be a total return that includes them.
        self.dividendYield = getattr(model,'dividendYield',0)
        self.preMedicareHealth = getattr(model,'preMedicareHealth',PreMedicareHealthDefault)
        # hack to avoid recursion loops: amounts that depend on this year's
        # withdrawals are taxed next year
        self.pretaxWithdrawn=0
        self.lastPretaxWithdrawn=0
        self.realizedGains=0
        self.dividends=0
        self.capitalLossCarryover=0
        self.incomeLookback=deque(maxlen=3)
        if model.SandPReturnsStartYear > 0:
            assert model.SandPReturnsStartYear >= 1871
        self.marketReturnsIndex = self.model.SandPReturnsStartYear-1871

    def update(self):
        if self.model.SandPReturnsStartYear > 0 and \
            self.marketReturnsIndex+1<len(SandP_InflationCorrectedReturns_Since1871):
            # use historical inflation-corrected market return data
            lastYear = SandP_InflationCorrectedReturns_Since1871[self.marketReturnsIndex]
            thisYear = SandP_InflationCorrectedReturns_Since1871[self.marketReturnsIndex+1]
            # the index excludes dividends, so add them back
            self.model.marketReturn = (thisYear/lastYear)-1+self.dividendYield
            self.marketReturnsIndex+=1 # move forward a year
        else: # use an average number
            self.model.marketReturn = self.model.marketReturnAvg
        if len(self.people)==1: self.filingStatus=Single
        else: self.filingStatus=Married

        wages,payrollTax = self.calcWages()
        self.socsecIncome = self.calcSocsecIncome()
        # how much are we contributing to roth/pretax
        rothContrib,pretaxContrib = self.calcRothAndPretaxContrib()
        self.rmd = self.calcRMD()
        self.pretax-=self.rmd

        # ordinary income, excluding socsec and roth conversions.
        # includes last year's pretax withdrawal (see hack above)
        ordinary = wages-pretaxContrib+self.rmd+self.lastPretaxWithdrawn
        # last year's dividends and realized gains (taxed as LTCG)
        capgains = self.dividends+self.realizedGains+self.capitalLossCarryover
        self.capitalLossCarryover = 0
        if capgains < 0:
            lossDeduction = min(-capgains,CapitalLossLimit)
            ordinary -= lossDeduction
            self.capitalLossCarryover = capgains+lossDeduction
            capgains = 0

        fedDeduction = FedTax.deduction[self.filingStatus] + \
            FedTax.deduction65[self.filingStatus]*sum(p.age>=65 for p in self.people)
        def fedOrdinaryTaxable(convert):
            socsecTaxable = self.calcSocsecTaxable(ordinary+convert+capgains,self.socsecIncome)
            return ordinary+convert+socsecTaxable-fedDeduction

        # optional roth conversion: convert enough to fill up a bracket.
        # rothConvertBracket=0 fills the 32% bracket, 1 the 24%, 2 the 22%,
        # 3 the 12%, 4 the 10% (the +1 skips the 37% bracket)
        convertBracket=self.model.rothConvertBracket
        self.convert=0
        if convertBracket>=0:
            target = FedTax.brackets[self.filingStatus][convertBracket+1]
            if fedOrdinaryTaxable(self.pretax) <= target:
                self.convert = self.pretax
            elif fedOrdinaryTaxable(0) < target:
                # taxable socsec makes this nonlinear, so bisect
                lo,hi = 0,self.pretax
                for _ in range(60):
                    mid = (lo+hi)/2
                    if fedOrdinaryTaxable(mid) < target: lo = mid
                    else: hi = mid
                self.convert = lo
            self.roth+=self.convert # add to roth
            self.pretax-=self.convert # remove from pretax

        socsecTaxable = self.calcSocsecTaxable(ordinary+self.convert+capgains,self.socsecIncome)
        agi = ordinary+self.convert+socsecTaxable+capgains
        self.incomeLookback.append(agi) # simplification: magi==agi
        fedTaxableOrdinary = fedOrdinaryTaxable(self.convert)
        fedTaxableCapgains = capgains
        if fedTaxableOrdinary < 0: # unused deduction offsets capital gains
            fedTaxableCapgains = max(0,capgains+fedTaxableOrdinary)
            fedTaxableOrdinary = 0
        self.fedtax,self.topBracket,self.topBracketAmount = self.calcTax(fedTaxableOrdinary,FedTax)
        self.fedtax += self.calcCapgainsTax(fedTaxableOrdinary,fedTaxableCapgains)
        self.fedtax += 0.038*max(0,min(capgains,agi-FedTax.niitThreshold[self.filingStatus]))
        # california taxes capital gains as income, but not socsec
        stateTaxableIncome = ordinary+self.convert+capgains-StateTax.deduction[self.filingStatus]
        self.statetax,_,_ = self.calcTax(stateTaxableIncome,StateTax)
        self.statetax += 0.01*max(0,stateTaxableIncome-StateTax.mentalHealthThreshold)
        tottax = self.fedtax+self.statetax

        self.pretax += pretaxContrib
        self.roth += rothContrib
        self.health = self.calcHealth(self.incomeLookback[0])
        self.totExpenses = rothContrib+pretaxContrib+payrollTax+tottax+self.model.expenses+self.health
        self.totincome = wages+self.rmd+self.socsecIncome
        netcash = self.totincome - self.totExpenses
        self.pretaxWithdrawn=0
        self.realizedGains=0
        if netcash >= 0: # have excess, put in taxable
            self.taxable += netcash
            self.taxableBasis += netcash
        else: # we have to withdraw to cover the shortfall
            shortfall = -netcash
            # take from taxable first
            fromTaxable = min(shortfall,self.taxable)
            if fromTaxable > 0:
                basisFraction = self.taxableBasis/self.taxable
                self.realizedGains = fromTaxable*(1-basisFraction)
                self.taxableBasis -= fromTaxable*basisFraction
                self.taxable -= fromTaxable
                shortfall -= fromTaxable
            # then pretax
            self.pretaxWithdrawn = min(shortfall,self.pretax)
            self.pretax -= self.pretaxWithdrawn
            shortfall -= self.pretaxWithdrawn
            # then roth
            if shortfall > self.roth:
                print('*** bankrupt ***')
                import sys
                sys.exit(-1)
            self.roth -= shortfall
        self.lastPretaxWithdrawn = self.pretaxWithdrawn

        # dividends (taxed next year) are reinvested, adding to basis
        if self.model.SandPReturnsStartYear > 0:
            self.dividends = self.taxable*self.dividendYield
            self.taxableBasis += self.dividends
        # market returns
        self.pretax*=(1+self.model.marketReturn)
        self.roth*=(1+self.model.marketReturn)
        self.taxable*=(1+self.model.marketReturn)

    # see the calculator here:
    # https://www.covisum.com/resources/taxable-social-security-calculator
    # another interesting paper here:
    # https://www.financialplanningassociation.org/sites/default/files/2020-09/July2018_Contribution_Reichenstein.pdf
    def calcSocsecTaxable(self, otherIncome, socsecIncome):
        # simplifying assumption: assume tax-exempt interest is 0.
        # note these thresholds are not inflation-indexed, so in a real-dollar
        # model they should really shrink over time.
        provisional_income = otherIncome + 0.5 * socsecIncome

        if self.filingStatus == Single:
            base1, base2 = 25, 34
        elif self.filingStatus == Married:
            base1, base2 = 32, 44

        if provisional_income <= base1:
            taxable_ssi = 0
        elif provisional_income <= base2:
            taxable_ssi = min(0.5 * (provisional_income - base1), 0.5 * socsecIncome)
        else:
            taxable_ssi = 0.85 * (provisional_income - base2) + \
                min(0.5 * (base2 - base1), 0.5 * socsecIncome)
        return min(taxable_ssi, 0.85 * socsecIncome)

    def calcIrmaa(self,magi):
        # this income "looks back" 2 years
        # 2025 values: (magi low, magi high, monthly part B surcharge in dollars,
        # monthly part D surcharge in dollars).  check the latest thresholds.
        irmaa_thresholds = (((106, 133, 74.00, 13.70),
                             (133, 167, 185.00, 35.30),
                             (167, 200, 295.90, 57.00),
                             (200, 500, 406.90, 78.60),
                             (500, float('inf'), 443.90, 85.80)),
                            ((212, 266, 74.00, 13.70),
                             (266, 334, 185.00, 35.30),
                             (334, 400, 295.90, 57.00),
                             (400, 750, 406.90, 78.60),
                             (750, float('inf'), 443.90, 85.80)))

        for threshold in irmaa_thresholds[self.filingStatus]:
            low, high, part_b, part_d = threshold
            if low < magi <= high:
                return 12*part_b/1000 + 12*part_d/1000 # convert to annual kilobucks

        return 0

    def calcRothAndPretaxContrib(self):
        roth=0
        pretax=0
        for p in self.people:
            if p.age < p.retireAge:
                roth+=p.salary*p.rothFraction
                pretax+=p.salary*p.pretaxFraction
        return roth,pretax

    def calcHealth(self,magi):
        # simplification: assume employer coverage while working
        health = 0
        for p in self.people:
            if p.age >= MedicareAge:
                health+=(.185*12) # part B
                health+=(.145*12) # part D, approximate
                health+=(.2*12)   # part G supplemental insurance, approximate
                health+=self.calcIrmaa(magi)
            elif p.age >= p.retireAge:
                health+=self.preMedicareHealth
        return health

    def calcRMD(self):
        # simplification: assume both spouses are same age so
        # we don't have to divide up pretax balances
        age = self.people[0].age
        birthYear = self.model.year-age
        rmdAge = 75 if birthYear>=1960 else 73
        if age>=rmdAge:
            return self.pretax/RMDTable[min(age,120)]
        else: return 0

    def calcWages(self):
        wages = 0
        payrollTax = 0
        for p in self.people:
            if p.age < p.retireAge:
                wages+=p.salary
                payrollTax += 0.062*min(p.salary,SocsecWageCap) # socsec
                payrollTax += 0.0145*p.salary # medicare
                # additional medicare (simplification: per-person threshold)
                payrollTax += 0.009*max(0,p.salary-200)
                payrollTax += 0.012*p.salary # california SDI (no wage cap)
        return wages,payrollTax

    def calcSocsecIncome(self):
        return sum(p.socsecIncome for p in self.people if p.age >= p.socsecAge)

    def calcTax(self,income,taxtype):
        tax=0
        firsttime=1
        topBracket=0
        topBracketAmount=0
        # depends on the tax bracket table being in descending order
        for rate,bracket in zip(taxtype.rates,taxtype.brackets[self.filingStatus]):
            if income>bracket:
                amountInBracket = income-bracket
                tax += rate*amountInBracket
                income -= amountInBracket
                if firsttime:
                    firsttime=0
                    topBracket=rate
                    topBracketAmount=amountInBracket
        return tax,topBracket,topBracketAmount

    # see calculator here: https://www.nerdwallet.com/article/taxes/capital-gains-tax-rates
    # income is federal taxable ordinary income (after deductions)
    def calcCapgainsTax(self,income,ltcg):
        if self.filingStatus==Married:
            threshold_0 = 96.700    # up to here, LTCG is taxed at 0%
            threshold_15 = 600.050  # up to here, LTCG (after the 0% portion) is taxed at 15%
        else:
            threshold_0 = 48.350    # up to here, LTCG is taxed at 0%
            threshold_15 = 533.400  # up to here, LTCG (after the 0% portion) is taxed at 15%

        # Determine how much of the LTCG falls into the 0% bracket.
        # If ordinary income is below the threshold, some LTCG will be "covered"
        # by the 0% zone.
        available_0_rate = max(0, threshold_0 - income)
        portion_0 = min(ltcg, available_0_rate)

        # Remaining LTCG after the 0% portion:
        remaining_ltcg = ltcg - portion_0

        # Next, determine how much LTCG falls into the 15% bracket.
        # The 15% bracket starts at the greater of (income, threshold_0)
        # and goes up to threshold_15.
        current_income_after_0 = income + portion_0
        available_15_rate = max(0, threshold_15 - current_income_after_0)
        portion_15 = min(remaining_ltcg, available_15_rate)

        # Any remaining LTCG falls into the 20% bracket.
        portion_20 = remaining_ltcg - portion_15

        tax = 0.15 * portion_15 + 0.20 * portion_20
        return tax

def printYear(year,people,balances):
    print(f"{year} {balances.totincome:4.0f} {balances.totExpenses:4.0f} {balances.taxable:5.0f} {balances.roth:5.0f} {balances.pretax:5.0f} {balances.fedtax:4.0f} {balances.statetax:4.0f} {balances.topBracket:4.2f} {balances.topBracketAmount:4.0f} {balances.rmd:4.0f} {balances.pretaxWithdrawn:4.0f} {balances.convert:4.0f} {balances.health:4.0f} {balances.model.marketReturn:5.2f} {balances.filingStatus:2d}")

from finparams import modelParams,personParams
model = Model(modelParams)
model.people = [Person(p) for p in personParams]
balances = Balances(model)
print("Year Incm Exps  Txbl  Roth  Ptax  Fed   CA Brkt BrkA  RMD PtxW Cnvt Hlth  Rtrn FS")
while model.alive():
    balances.update()
    printYear(model.year,model.people,balances)
    model.newYear()
