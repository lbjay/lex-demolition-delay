# Demolition review under the proposed amendment

**Numbered, highlighted steps are the ones the petition would change. The public hearing, the Commission’s test for harm and the length of the delay stay the same.**

```mermaid
%%{init: {"themeVariables": {"fontSize": "21px"}, "flowchart": {"wrappingWidth": 420, "nodeSpacing": 40, "rankSpacing": 30, "padding": 8}}}%%
flowchart TB
    subgraph APPLIES["Does review apply?"]
        direction LR
        FILE(["Owner applies<br/>for a permit"])
        WORK{{"<b>1. Is the work demolition?</b><br/>Whole building, or more than half<br/>of its exterior walls or roof"}}
        LISTED{{"<b>2. Is the building<br/>listed as significant?</b><br/>Status lookup when the<br/>application is received"}}
        CLEAR(["No Historical<br/>Commission review"])
        FILE --> WORK
        WORK -->|Yes| LISTED
        WORK -->|No| CLEAR
        LISTED -->|No| CLEAR
    end
    subgraph REVIEW["If yes to both: Historical Commission review"]
        direction LR
        HEAR["Commission holds<br/>a public hearing"]
        HARM{{"Would demolition harm<br/>the Town’s heritage?"}}
        DELAY["“Preferably preserved”:<br/>permit delayed up to 21 months<br/>(12 for certain housing sites)"]
        ISSUE["Demolition permit<br/>may be issued"]
        HEAR --> HARM
        HARM -->|No| ISSUE
        HARM -->|Yes| DELAY
        DELAY --> ISSUE
    end
    subgraph AFTER["After review"]
        direction LR
        BEGIN{{"<b>3. Has demolition begun in time?</b><br/>Within one year of when a permit<br/>could first be issued"}}
        DONE(["Demolition may proceed"])
        AGAIN(["Review expires. Demolition needs<br/>a new application and review"])
        BEGIN -->|Yes| DONE
        BEGIN -->|No| AGAIN
    end
    APPLIES --> REVIEW
    REVIEW --> AFTER

    classDef default fill:#ffffff,stroke:#5b6f7d,stroke-width:1.5px,color:#173249
    classDef changed fill:#cfe6f7,stroke:#5b6f7d,stroke-width:1.5px,color:#173249
    classDef stage fill:#f3f6f7,stroke:#ccd8d9,color:#173249,font-weight:bold
    class WORK,LISTED,BEGIN changed
    class APPLIES,REVIEW,AFTER stage
```

| Step | Today | Under the petition |
| --- | --- | --- |
| 1. Is the work demolition? | The bylaw covers “substantially” removing a building “or any portions thereof”, with no measure. Commission policy also counts removing significant cladding or windows, or more than one exterior wall. | Removing the whole building, or more than 50% of its exterior wall area or roof area within three years. Replacing siding, roofing, windows or doors does not count if the structure remains. |
| 2. Is the building listed as significant? | It qualifies through the National Register, the Town’s Cultural Resources Inventory (even with its survey pending) or a separate Commission vote. The bylaw sets no date for deciding. | The National Register route, including pending applications, is unchanged. An Inventory building also needs a state inventory (MACRIS) form describing its significance or its area’s; without one it is not reviewed. The separate vote ends. New Inventory entries need a finding of significance. |
| 3. Has demolition begun in time? | The bylaw does not address expiration or changes of owner. Commission policy generally allows one year to substantially finish if there was no delay. After a delay, it allows six months to apply and six more to substantially finish. A new owner must apply again unless the Commission decides otherwise. | One year to begin under a valid permit, with or without a delay. Time in appeals or court does not count. No outcome expires before July 1, 2028. The Commission may require a new hearing after an arm’s-length transfer of ownership and control. Other transfers of title do not, by themselves, restart the process. |

Buildings in Historic Districts and Neighborhood Conservation Districts follow separate rules, now and under the petition. Sources: Chapter 19 of the Town Code; Historical Commission policies on expiration (2012, amended 2017) and substantial demolition (2023).
