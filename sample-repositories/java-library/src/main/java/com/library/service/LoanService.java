package com.library.service;

import com.library.model.Book;

public interface LoanService {
    Book borrow(Long bookId);
}
