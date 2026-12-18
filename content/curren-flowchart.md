# Lexington’s current demolition delay process

**Section 19-3A sets no date for determining whether a building is significant.**

```mermaid
%%{init: {"layout":"dagre","theme":"base","themeVariables":{"fontFamily":"Noto Sans ExtraCondensed","fontSize":"17px","lineColor":"#344d60","edgeLabelBackground":"#ffffff","primaryTextColor":"#162e44"},"flowchart":{"curve":"linear","nodeSpacing":14,"rankSpacing":26,"padding":5,"wrappingWidth":520}}}%%
flowchart TD
    FILE(["Proposed work outside a Historic District<br/>or Neighborhood Conservation District"])
    WORK["Does the work count as demolition under § 19-2?<br/>The Historical Commission’s 2023 interpretation of “substantial”<br/>includes removing a chimney or lifting a building."]
    SKIP(["No referral under § 19-3A"])
    LISTED["Is the building or portion listed on the National Register<br/>of Historic Places, within a listed area or the subject<br/>of a pending application for National Register listing?"]
    LOCAL["Is it on Lexington’s Cultural Resources Inventory,<br/>even if the survey is incomplete?"]
    VOTE["Did the Commission vote to find it significant under § 19-2<br/>and notify the owner and Building Commissioner in person<br/>or by certified mail within 10 days of the vote?"]
    OUT(["No Commission review under § 19-3"])
    REFER["The Building Commissioner forwards the demolition permit<br/>application to the Commission and withholds the permit.<br/>The Commission gives notice and holds a public hearing."]
    HARM["Would demolition harm the Town’s historical<br/>or architectural heritage or resources?"]
    CLEAR["The Commission must notify the Building<br/>Commissioner within 10 days of its finding (§ 19-3C)."]
    HOLD["Preferably preserved (§ 19-3D–E). The delay begins.<br/>Commission notifies the applicant and Commissioner."]
    EARLY["Has the Building Commissioner received written notice<br/>of early release from the Commission (§ 19-3F(1)–(2))?"]
    HOUSING["Does the lot have a qualifying housing approval? (§ 19-3F(3))"]
    SHORT["12 months from the finding"]
    LONG["21 months from the finding"]
    ISSUE(["The Building Commissioner may issue the permit<br/>if all other requirements are met."])

    FILE --> WORK
    WORK -->|No| SKIP
    WORK -->|Yes| LISTED
    LISTED -->|Yes| REFER
    LISTED -->|No| LOCAL
    LOCAL -->|Yes| REFER
    LOCAL -->|No| VOTE
    VOTE -->|Yes| REFER
    VOTE -->|No| OUT
    REFER --> HARM
    HARM -->|No| CLEAR
    HARM -->|Yes| HOLD
    HOLD --> EARLY
    CLEAR -->|On receipt or after 15 days from<br/>the hearing without notice| ISSUE
    EARLY -->|Yes| ISSUE
    EARLY -->|No| HOUSING
    HOUSING -->|Yes| SHORT
    HOUSING -->|No| LONG
    SHORT -->|When elapsed| ISSUE
    LONG -->|When elapsed| ISSUE

    classDef start fill:#214666,stroke:#163754,color:#fff
    classDef question fill:#f3f8fd,stroke:#346789,color:#112f48,stroke-width:2px
    classDef step fill:#fafbfc,stroke:#708293,color:#1d3448
    classDef delay fill:#fff6e4,stroke:#ad6a18,color:#633705
    classDef result fill:#ebf9f4,stroke:#26745d,color:#124d3b
    class FILE start
    class WORK,LISTED,LOCAL,VOTE,HARM,EARLY,HOUSING question
    class REFER,CLEAR step
    class HOLD,SHORT,LONG delay
    class OUT,SKIP,ISSUE result
```
