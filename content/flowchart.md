# Lexington demolition delay process

```mermaid
%%{init: {"layout":"dagre","theme":"base","themeVariables":{"fontFamily":"Noto Sans ExtraCondensed","fontSize":"17px","lineColor":"#344d60","edgeLabelBackground":"#ffffff","primaryTextColor":"#162e44"},"flowchart":{"curve":"linear","nodeSpacing":14,"rankSpacing":26,"padding":5,"wrappingWidth":520}}}%%
flowchart TD
    FILE(["Building Commissioner receives the application"])
    LISTED["On that date, is the building or portion listed<br/>on the National Register, within a listed area,<br/>or in Lexington’s Cultural Resources Inventory?"]
    WORK["Does the Building Commissioner classify<br/>the work as demolition under § 19-2?"]
    OUT(["No Commission review under § 19-3"])
    SKIP(["No referral under § 19-3A"])
    PRIOR["Does a prior review still cover this work under § 19-3G?"]
    KEEP["No new hearing.<br/>Is the original delay still running?"]
    REFER["Commissioner refers the case and withholds the permit.<br/>Commission gives notice and holds a public hearing."]
    HARM["Would demolition harm the Town’s historical<br/>or architectural heritage or resources?"]
    CLEAR["Commission gives notice within<br/>10 days of its finding (§ 19-3C)."]
    HOLD["Preferably preserved (§ 19-3D–E). The delay begins.<br/>Commission notifies the applicant and Commissioner."]
    EARLY["Has the Commission authorized early release?"]
    HOUSING["Does the lot have a qualifying housing approval? (§ 19-3F(3))"]
    SHORT["12 months from the finding"]
    LONG["21 months from the finding"]
    ISSUE(["The Building Commissioner may issue the permit<br/>if all other requirements are met."])
    RELY["Any owner may rely on the review for three years<br/>from the first date the permit could be issued.<br/>See the notes for exceptions under § 19-3G."]

    FILE --> LISTED
    LISTED -->|No| OUT
    LISTED -->|Yes| WORK
    WORK -->|No| SKIP
    WORK -->|Yes| PRIOR
    PRIOR -->|No| REFER
    PRIOR -->|Yes| KEEP
    REFER --> HARM
    HARM -->|No| CLEAR
    HARM -->|Yes| HOLD
    HOLD --> EARLY
    KEEP -->|Yes| EARLY
    KEEP -->|No| ISSUE
    CLEAR -->|On receipt| ISSUE
    EARLY -->|Yes| ISSUE
    EARLY -->|No| HOUSING
    HOUSING -->|Yes| SHORT
    HOUSING -->|No| LONG
    SHORT -->|When elapsed| ISSUE
    LONG -->|When elapsed| ISSUE
    ISSUE --> RELY

    classDef start fill:#214666,stroke:#163754,color:#fff
    classDef question fill:#f3f8fd,stroke:#346789,color:#112f48,stroke-width:2px
    classDef step fill:#fafbfc,stroke:#708293,color:#1d3448
    classDef delay fill:#fff6e4,stroke:#ad6a18,color:#633705
    classDef result fill:#ebf9f4,stroke:#26745d,color:#124d3b
    class FILE start
    class LISTED,WORK,PRIOR,KEEP,HARM,EARLY,HOUSING question
    class REFER,CLEAR,RELY step
    class HOLD,SHORT,LONG delay
    class OUT,SKIP,ISSUE result
```
