package com.library.web;

import com.library.model.Book;
import com.library.service.LoanService;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/loans")
public class LoanController {
    @Autowired
    private LoanService loans;

    @PostMapping("/{bookId}")
    public Book borrow(@PathVariable Long bookId) {
        return loans.borrow(bookId);
    }
}
