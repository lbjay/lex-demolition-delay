# Which buildings qualify as significant for permit review?

**2027 Annual Town Meeting citizens’ petition · Proposed §§ 19-2 and 19-3A**

```mermaid
%%{init: {"layout":"dagre","theme":"base","themeVariables":{"fontFamily":"Noto Sans ExtraCondensed","fontSize":"18px","lineColor":"#344d60","edgeLabelBackground":"#ffffff","primaryTextColor":"#162e44"},"flowchart":{"curve":"linear","nodeSpacing":22,"rankSpacing":30,"padding":8,"wrappingWidth":520}}}%%
flowchart TD
    DATE(["Assess each demolition permit application separately.<br/>Use the building’s status on the date the<br/>Building Commissioner receives that application."])
    DISTRICT["Is the building or portion in a Historic District<br/>or a Neighborhood Conservation District?"]
    REGISTER["Is it listed on the National Register of Historic Places,<br/>within an area listed on the Register or the subject<br/>of a pending application for listing on the Register?"]
    LOCAL["Is it on Lexington’s Cultural Resources Inventory?"]
    FORM["Does a completed form in the Massachusetts<br/>Historical Commission’s Inventory of Historic and<br/>Archaeological Assets of the Commonwealth<br/>identify the building or portion?"]
    OUT(["Does not qualify under § 19-3"])
    NATIONAL(["Qualifies under paragraph A<br/>of SIGNIFICANT BUILDING"])
    BOTH(["Qualifies under paragraph B<br/>of SIGNIFICANT BUILDING"])

    DATE --> DISTRICT
    DISTRICT -->|Yes| OUT
    DISTRICT -->|No| REGISTER
    REGISTER -->|Yes| NATIONAL
    REGISTER -->|No| LOCAL
    LOCAL -->|No| OUT
    LOCAL -->|Yes| FORM
    FORM -->|No| OUT
    FORM -->|Yes| BOTH

    classDef start fill:#214666,stroke:#163754,color:#fff
    classDef question fill:#f3f8fd,stroke:#346789,color:#112f48,stroke-width:2px
    classDef stop fill:#fff6e4,stroke:#ad6a18,color:#633705
    classDef result fill:#ebf9f4,stroke:#26745d,color:#124d3b
    class DATE start
    class DISTRICT,REGISTER,LOCAL,FORM question
    class OUT stop
    class NATIONAL,BOTH result
```
