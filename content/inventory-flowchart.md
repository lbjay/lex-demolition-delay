# Adding a building to Lexington’s Cultural Resources Inventory

**2027 Annual Town Meeting citizens’ petition · Proposed § 19-8**

```mermaid
%%{init: {"layout":"dagre","theme":"base","themeVariables":{"fontFamily":"Noto Sans ExtraCondensed","fontSize":"18px","lineColor":"#344d60","edgeLabelBackground":"#ffffff","primaryTextColor":"#162e44"},"flowchart":{"curve":"linear","nodeSpacing":22,"rankSpacing":30,"padding":8,"wrappingWidth":380}}}%%
flowchart TD
    FORM["Does the state inventory include a completed Form B for the building?"]
    PREPARE["Prepare and submit Form B to the MHC."]
    NOTICE["Historical Commission sends written notice to the owner."]
    VOTE["Commission votes to approve the proposed listing?"]
    OUT(["Documentation only"])
    EFFECT(["Listing takes effect when entered in the local Inventory."])

    FORM -->|No| PREPARE
    PREPARE -->|MHC includes the form in the state inventory| NOTICE
    FORM -->|Yes| NOTICE
    NOTICE --> VOTE
    VOTE -->|No| OUT
    VOTE -->|Yes| EFFECT

    classDef question fill:#f3f8fd,stroke:#346789,color:#112f48,stroke-width:2px
    classDef step fill:#fafbfc,stroke:#708293,color:#1d3448
    classDef stop fill:#fff6e4,stroke:#ad6a18,color:#633705
    classDef result fill:#ebf9f4,stroke:#26745d,color:#124d3b
    class FORM,VOTE question
    class PREPARE,NOTICE step
    class OUT stop
    class EFFECT result
```
