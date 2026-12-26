# RAG evaluation results

- Model: llama3.2:3b, top_k 3, minimum score 0.3
- **Correct citations: 15/15 (100%)**, target 80%
- Retrieval hit rate: 12/12 (100%)
- Median answer time: 66 s

| # | Question | Expected | Cited | Auto | Human check |
|---|---|---|---|---|---|
| 1 | What risks does Apple describe about relying on outsourcing partners and manufacturing in Asia? | AAPL 1A | AAPL 1A | PASS | |
| 2 | What drove the change in Apple's Services net sales? | AAPL 7 | AAPL 7 | PASS | |
| 3 | What does Microsoft say about cyberattacks and security threats in its risk factors? | MSFT 1A | MSFT 1A | PASS | |
| 4 | What drove Microsoft's Azure and cloud services revenue growth? | MSFT 7 | MSFT 7 | PASS | |
| 5 | How dependent is Alphabet on advertising revenue according to its risk factors? | GOOGL 1A | GOOGL 1A | PASS | |
| 6 | What are Google's traffic acquisition costs? | GOOGL 7 | GOOGL 7 | PASS | |
| 7 | What explains the change in AWS sales at Amazon? | AMZN 7 | AMZN 7 | PASS | |
| 8 | How could changes to mobile operating systems hurt Meta's ad targeting? | META 1A/7 | META 7 | PASS | |
| 9 | What does Meta report about Reality Labs operating losses? | META 1A/7 | META 7 | PASS | |
| 10 | How do export controls affect NVIDIA's sales to China? | NVDA 1A/7 | NVDA 1A | PASS | |
| 11 | What drove NVIDIA's Data Center revenue growth? | NVDA 7 | NVDA 7 | PASS | |
| 12 | What supply chain risks does Cisco describe? | CSCO 1A/7 | CSCO 1A, CSCO 7 | PASS | |
| 13 | What are Intel's main risk factors? | Not found | none | PASS | |
| 14 | According to IBM's MD&A, why did revenue change? | Not found | none | PASS | |
| 15 | How many vehicles did Tesla deliver last year? | Not found | none | PASS | |

## Answers

### 1. What risks does Apple describe about relying on outsourcing partners and manufacturing in Asia?

Apple describes the risks of relying on outsourcing partners and manufacturing in Asia as including "diminished control over production and distribution" [1], which can lead to "adverse effects on the cost, quality or quantity of products manufactured or services provided" [1]. Additionally, global supply chains can be highly concentrated, and an escalation of geopolitical tensions, conflict or instability in regions such as China, India, Japan, South Korea, Taiwan, and Vietnam could result in significant disruptions [3].

- [1] AAPL FY2025 Item 1A, score 0.664, https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/: d primarily in China mainland, India, Japan, South Korea, Taiwan and Vietnam, in addition to sourcing from partners and facilities located in the U.S. The Company relies on single-source partners in the U.S., Asia and Europe to supply and manufacture many components, and on partners primarily locate
- [3] AAPL FY2026 Item 1A, score 0.671, https://www.sec.gov/Archives/edgar/data/320193/000032019326000026/: U.S. representing a majority of the Company’s total net sales, and the Company believes that it generally benefits from growth in international trade. A significant majority of the Company’s manufacturing is performed in whole or in part by outsourcing partners located primarily in China mainland, I

### 2. What drove the change in Apple's Services net sales?

According to sources [1] and [2], the change in Apple's Services net sales was primarily driven by higher net sales from advertising, the App Store, and cloud services. [1] states that Services net sales increased during 2025 compared to 2024 primarily due to higher net sales from these areas. [2] also mentions that Services net sales increased during 2025 compared to 2024 primarily due to higher net sales from advertising, the App Store, and cloud services.

- [1] AAPL FY2025 Item 7, score 0.682, https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/: acific Rest of Asia Pacific net sales increased during 2025 compared to 2024 primarily due to higher net sales of iPhone, Services and Mac. Apple Inc. \| 2025 Form 10-K \| 22 Products and Services Performance The following table shows net sales by category for 2025, 2024 and 2023 (dollars in millions)
- [2] AAPL FY2025 Item 7, score 0.715, https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/: to higher net sales of Pro models. Mac Mac net sales increased during 2025 compared to 2024 primarily due to higher net sales of laptops and desktops. iPad iPad net sales increased during 2025 compared to 2024 primarily due to higher net sales of iPad Air, iPad mini and iPad, partially offset by low

### 3. What does Microsoft say about cyberattacks and security threats in its risk factors?

According to the available sources, Microsoft states that cyberattacks and security threats are a significant challenge to companies like itself, whose business is providing technology products and services to others. [3] Threats to or attacks on its own infrastructure, such as nation-state attacks, have also affected its customers and may do so in the future. [1] Cyberattacks could adversely impact its customers even if its production services are not directly compromised. [2] Adversaries tend to focus their efforts on the most popular operating systems, programs, and services, including many of Microsoft's, as well as customers with sensitive data, and Microsoft expects this to continue [1, 2, 3].

- [1] MSFT FY2026 Item 1A, score 0.647, https://www.sec.gov/Archives/edgar/data/789019/000119312526323660/: ms by, for example, injecting malware, including through software updates or compromised supplier or open-source software code, accounts, or hardware. Incidents involving the supply chain, including third-party vendors, suppliers, service providers, open-source software, or customer environments, ma
- [2] MSFT FY2026 Item 1A, score 0.568, https://www.sec.gov/Archives/edgar/data/789019/000119312526323660/: rds, particularly in complex customer environments, increasing the risk that security measures will be insufficient to address newly emerging threats. Customers of widely varied sizes and technical sophistication use our technology, and consequently may still have limited capabilities and resources
- [3] MSFT FY2025 Item 1A, score 0.546, https://www.sec.gov/Archives/edgar/data/789019/000095017025100235/: products and services is important in our customers’ decisions to purchase or use our products or services across cloud and on-premises environments. Security threats are a significant challenge to companies like us, whose business is providing technology products and services to others. Threats to

### 4. What drove Microsoft's Azure and cloud services revenue growth?

Demand for services across the platform with continued growth across all workloads, driven by Azure and other cloud services, increased 41% [3].

- [3] MSFT FY2026 Item 7, score 0.784, https://www.sec.gov/Archives/edgar/data/789019/000119312526323660/: increased $31.5 billion or 30%. • Server products and cloud services revenue increased $31.0 billion or 31% driven by Azure and other cloud services. Azure and other cloud services revenue grew 41% driven by demand for services across the platform with continued growth across all workloads. Server p

### 5. How dependent is Alphabet on advertising revenue according to its risk factors?

Alphabet generates more than 70% of its total revenues from online advertising in 2025, which is a significant portion of its business, according to [1]. This dependence on advertising revenue poses risks, including reduced spending by advertisers, shifts in online advertising, and new or evolving advertising formats that could harm its business, according to [1].

- [1] GOOGL FY2025 Item 1A, score 0.626, https://www.sec.gov/Archives/edgar/data/1652044/000165204426000018/: file with the SEC, and any references to our websites are intended to be inactive textual references only. 8. Table of Contents Alphabet Inc. ITEM 1A. RISK FACTORS Our operations and financial results are subject to various risks and uncertainties, including but not limited to those described below,

### 6. What are Google's traffic acquisition costs?

Google's traffic acquisition costs primarily include payments to content providers from whom they license video and other content for distribution, primarily related to YouTube, as well as other costs related to their technical infrastructure, such as depreciation expense, employee compensation expenses, and inventory and other costs related to the devices they sell [1]. Additionally, traffic acquisition costs paid to their distribution partners and Google Network partners are expected to increase as their advertising revenues grow [2].

- [1] GOOGL FY2025 Item 7, score 0.646, https://www.sec.gov/Archives/edgar/data/1652044/000165204426000018/: ginal equipment manufacturers, and software developers; and ◦ amounts paid to Google Network partners primarily for ads displayed on their properties. • Other cost of revenues primarily includes: ◦ content acquisition costs, which are payments to content providers from whom we license video and othe
- [2] GOOGL FY2025 Item 7, score 0.582, https://www.sec.gov/Archives/edgar/data/1652044/000165204426000018/: nt investments in areas of strategic focus as we seek to develop new, innovative offerings, and improve our existing offerings across our businesse s. A cquisitions and strategic investments remain important elements in our use of capital and contribute to the breadth and depth of our offerings, exp

### 7. What explains the change in AWS sales at Amazon?

The change in AWS sales at Amazon primarily reflects increased customer usage, partially offset by pricing changes primarily driven by long-term customer contracts [2].

- [2] AMZN FY2025 Item 7, score 0.719, https://www.sec.gov/Archives/edgar/data/1018724/000101872426000004/: year. The sales growth primarily reflects increased unit sales, including sales by third-party sellers, advertising sales, and subscription services. Increased unit sales were driven largely 24 Table of Contents by our continued focus on price, selection, and convenience for our customers, including

### 8. How could changes to mobile operating systems hurt Meta's ad targeting?

Changes to mobile operating systems, such as those made by Apple in 2021, can reduce Meta's ability to target and measure advertising on its platform, negatively impacting its advertising revenue [1, 2]. Specifically, these changes can limit the ability of websites and application developers to collect and use signals to target and measure advertising, which can negatively impact the size of budgets marketers are willing to commit to Meta and other advertising platforms [2].

- [2] META FY2024 Item 7, score 0.639, https://www.sec.gov/Archives/edgar/data/1326801/000132680125000017/: nalized ads, which are expected to be less relevant and effective than our premium ad offerings. We are engaging with regulators on our consent model. In addition, mobile operating system and browser providers, such as Apple and Google, have implemented product changes and/or announced future plans

### 9. What does Meta report about Reality Labs operating losses?

Meta reports that Reality Labs' operating losses increased by $1.46 billion, or 8%, compared to 2024, driven by higher RL costs and expenses. The main reasons for the increase in RL costs and expenses are: (1) increases in employee compensation and other personnel-related expenses, (2) estimated losses on non-cancelable purchase commitments for RL inventory, and (3) technology development costs. [2]

- [2] META FY2025 Item 7, score 0.601, https://www.sec.gov/Archives/edgar/data/1326801/000162828026003942/: es was primarily due to increases in employee compensation, infrastructure costs, costs associated with partner arrangements, and legal-related costs. Reality Labs RL loss from operations in 2025 increased $1.46 billion, or 8%, compared to 2024, driven by higher RL costs and expenses. RL costs and e

### 10. How do export controls affect NVIDIA's sales to China?

Export controls have in the past and may in the future negatively impact demand for our products and services not only in China, but also in other markets, such as Europe, Latin America, and Southeast Asia [1]. Export controls have already and may in the future encourage customers outside China and other impacted regions to “design-out” certain U.S. semiconductors from their products to reduce the compliance burden and risk [3].

- [1] NVDA FY2026 Item 1A, score 0.693, https://www.sec.gov/Archives/edgar/data/1045810/000104581026000021/: that our customers purchase from our competitors rather than NVIDIA or other U.S. firms, harming our business, market position, and financial results. As a result, export controls have in the past and may in the future negatively impact demand for our products and services not only in China, but als
- [3] NVDA FY2026 Item 1A, score 0.711, https://www.sec.gov/Archives/edgar/data/1045810/000104581026000021/: g products, such as high-speed network interconnects, to limit the ability of downstream parties to create large clusters for frontier model training. Export controls have and are likely in the future to have a disproportionate impact on NVIDIA and may disadvantage us against certain of our competit

### 11. What drove NVIDIA's Data Center revenue growth?

NVIDIA's Data Center revenue growth was driven by demand for their Blackwell computing platform, which grew 59% year over year, and the introduction and continued ramp of NVLink compute fabric for GB200 and GB300 systems, which grew 142% year over year [1]. The growth of Ethernet and InfiniBand platforms also contributed to the increase in Data Center networking revenue [1].

- [1] NVDA FY2026 Item 7, score 0.688, https://www.sec.gov/Archives/edgar/data/1045810/000104581026000021/: formation. Headquartered in Santa Clara, California, NVIDIA was incorporated in California in April 1993 and reincorporated in Delaware in April 1998. Recent Developments, Future Objectives and Challenges Revenue growth in fiscal year 2026 was driven by data center compute and networking platforms f

### 12. What supply chain risks does Cisco describe?

Cisco describes supply chain risks including financial problems of contract manufacturers or component suppliers, shortage of adequate component supply or manufacturing capacity, and failure to estimate customer demand properly, which could negatively impact gross margins and business results [1]. Additionally, Cisco notes that not owning or operating manufacturing facilities and relying on an extended supply chain could also have an adverse impact on the supply of products and business results [1]. The company also mentions that entering into purchase commitments with contract manufacturers and suppliers can increase costs and risks, particularly related to securing supply and pricing for memory and certain components [3].

- [1] CSCO FY2025 Item 1A, score 0.662, https://www.sec.gov/Archives/edgar/data/858877/000085887725000111/: and Risks”, “Liquidity and Capital Resources—Inventory Supply Chain” under Item 7 and Note 14 to the Consolidated Financial Statements of this report. Supply chain issues, including financial problems of contract manufacturers or component suppliers, or a shortage of adequate component supply or man
- [3] CSCO FY2026 Item 7, score 0.586, https://www.sec.gov/Archives/edgar/data/858877/000085887726000132/: TS OF OPERATIONS (Continued) 2025 as a result of a legal dispute with a supplier, which did not recur in fiscal 2026, and to a lesser extent, pricing. The negative impacts from product mix were primarily due to higher Networking revenue. Productivity benefits were adversely impacted by higher memory

### 13. What are Intel's main risk factors?

Not found in the available sources.


### 14. According to IBM's MD&A, why did revenue change?

Not found in the available sources.


### 15. How many vehicles did Tesla deliver last year?

Not found in the available sources.

