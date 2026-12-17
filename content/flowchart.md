# Lexington demolition delay process

```mermaid
%%{init: {"layout":"dagre","theme":"base","themeVariables":{"fontFamily":"Noto Sans ExtraCondensed","fontSize":"17px","lineColor":"#344d60","edgeLabelBackground":"#ffffff","primaryTextColor":"#162e44"},"flowchart":{"curve":"linear","nodeSpacing":14,"rankSpacing":26,"padding":5,"wrappingWidth":520}}}%%
flowchart TD
    FILE(["For each application for work outside a Historic District<br/>or Neighborhood Conservation District, use the date<br/>the Building Commissioner receives that application."])
    LISTED["On that date, is the building or portion listed on the<br/>National Register, within a listed area or the subject<br/>of a pending application for National Register listing?"]
    LOCAL["On that date, is it on Lexington’s Cultural Resources<br/>Inventory and identified on a completed form in the<br/>Massachusetts Historical Commission’s Inventory of<br/>Historic and Archaeological Assets of the Commonwealth?"]
    WORK["Does the Building Commissioner classify<br/>the work as demolition under § 19-2?"]
    OUT(["No Commission review under § 19-3"])
    SKIP(["No referral under § 19-3A"])
    REFER["Commissioner refers the case and withholds the permit.<br/>Commission gives notice and holds a public hearing."]
    HARM["Would demolition harm the Town’s historical<br/>or architectural heritage or resources?"]
    CLEAR["Commission gives notice within<br/>10 days of its finding (§ 19-3C)."]
    HOLD["Preferably preserved (§ 19-3D–E). The delay begins.<br/>Commission notifies the applicant and Commissioner."]
    EARLY["Has the Commission authorized early release?"]
    HOUSING["Does the lot have a qualifying housing approval? (§ 19-3F(3))"]
    SHORT["12 months from the finding"]
    LONG["21 months from the finding"]
    ISSUE(["The Building Commissioner may issue the permit<br/>if all other requirements are met."])

    FILE --> LISTED
    LISTED -->|Yes| WORK
    LISTED -->|No| LOCAL
    LOCAL -->|Yes| WORK
    LOCAL -->|No| OUT
    WORK -->|No| SKIP
    WORK -->|Yes| REFER
    REFER --> HARM
    HARM -->|No| CLEAR
    HARM -->|Yes| HOLD
    HOLD --> EARLY
    CLEAR -->|On receipt| ISSUE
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
    class LISTED,LOCAL,WORK,HARM,EARLY,HOUSING question
    class REFER,CLEAR step
    class HOLD,SHORT,LONG delay
    class OUT,SKIP,ISSUE result
```
